"""Preenche o banco com dados FICTÍCIOS para demonstração e testes.
APAGA monitores, alunos, escalas, cautelas e usuários de demonstração.

    python manage.py carregar_exemplo
"""

from datetime import datetime, time, timedelta

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from acessos.models import Acesso, Delegacao
from alunos.models import Aluno, Impedimento, Pelotao
from core.models import Configuracao, RegistroAlteracao, registrar
from core.permissoes import ADMINISTRADOR, ALUNO, COMANDO, MONITOR, RESERVA
from escalas import regras
from escalas.models import EscalaDia, Funcao, Manutencao, Servico
from materiais.models import Cautela, Item, TipoMaterial
from monitores.models import Monitor, Permuta, Presenca, monitores_de_servico

SENHA_DEMO = "demo-cfap-2026"
ALUNOS_POR_PELOTAO = 40  # 25 pelotões × 40 = 1.000 alunos
SOBRENOMES = [
    "ARAÚJO", "BARBOSA", "CAMPOS", "DIAS", "FONSECA", "GALVÃO", "HOLANDA", "IGLESIAS", "JARDIM", "LOBATO",
    "MAGNO", "NASCIMENTO", "OTONI", "PRADO", "QUARESMA", "REZENDE", "SALES", "TORRES", "VALENTE", "XIMENES",
    "AMARAL", "BRAGA", "CORDEIRO", "DUTRA", "ESTEVÃO", "FROTA", "GUSMÃO", "HORTA", "JUCÁ", "LEMOS",
    "MOTA", "NERY", "PAIXÃO", "QUEIRÓS", "RIOS", "SERRÃO", "TEIXEIRA", "VASCONCELOS", "ZANINI", "AGUIAR",
]
INICIAIS = "ABCDEFGHJLMNPRST"
MONITORES = [
    ("3º Sgt PM", "AMORIM", "A"), ("Cb PM", "BEZERRA", "A"), ("Cb PM", "CASTELO", "A"), ("Sd PM", "DAMASCENO", "A"),
    ("3º Sgt PM", "FALCÃO", "B"), ("Cb PM", "GODINHO", "B"), ("Cb PM", "HERCULANO", "B"), ("Sd PM", "LACERDA", "B"),
    ("1º Sgt PM", "MOURÃO", "E"), ("Sd PM", "NOVAES", "E"),
]
ITENS = {"Colete balístico": ("CB", 20, 4), "Tonfa": ("TF", 15, 2), "Algema": ("AL", 10, 2),
         "Rádio HT": ("RD", 6, 2), "Lanterna": ("LT", 6, 2)}


def momento(dia, h, m):
    return timezone.make_aware(datetime.combine(dia, time(h, m)))


class Command(BaseCommand):
    help = "Apaga os dados operacionais e carrega dados fictícios de demonstração."

    @transaction.atomic
    def handle(self, *args, **opts):
        call_command("configurar_inicial", stdout=self.stdout)
        for modelo in (Delegacao, Cautela, Item, Servico, Manutencao, EscalaDia, Impedimento, Presenca, Permuta):
            modelo.objects.all().delete()
        User.objects.filter(username__in=["capitao", "cabo", "monitor", "reserva", "aluno", "aluno2"]).delete()
        Acesso.objects.all().delete()
        Aluno.objects.all().delete()
        Monitor.objects.all().delete()
        RegistroAlteracao.objects.all().delete()

        hoje = timezone.localdate()
        cfg = Configuracao.atual()
        cfg.data_referencia_grade_a = hoje
        cfg.estilo_grade = 2
        cfg.escalante = "SD PM ESCALANTE (EXEMPLO)"
        cfg.assinante_nome = "NOME DO CHEFE DO CORPO DE ALUNOS - CAP QOPM (EXEMPLO)"
        cfg.save()

        # alunos: número = pelotão × 100 + ordem (ex.: 1018 = 10º pelotão, aluno 18)
        k = 0
        for pel in Pelotao.objects.filter(ativo=True):
            for i in range(1, ALUNOS_POR_PELOTAO + 1):
                nome = f"{INICIAIS[k % len(INICIAIS)]}. {SOBRENOMES[k % len(SOBRENOMES)]}" if k % 3 == 0 else SOBRENOMES[k % len(SOBRENOMES)]
                Aluno.objects.create(numero=pel.numero * 100 + i, nome_guerra=nome, pelotao=pel)
                k += 1

        mons = [Monitor.objects.create(posto=p, nome_guerra=n, grade=g) for p, n, g in MONITORES]

        # escalas dos últimos 5 dias e dos próximos 2
        for d in range(-5, 3):
            dia = hoje + timedelta(days=d)
            e = regras.gerar_dia(dia)
            e.oficial_dia = ["2° TEN PM EXEMPLO", "1° TEN PM MODELO"][d % 2]
            e.adjunto = ["SUB TEN PM EXEMPLO", "SUB TEN PM MODELO"][d % 2]
            e.situacao = "publicada" if d <= 0 else "rascunho"
            e.save()

        # Situação real: um Aluno de Dia de amanhã recebeu dispensa médica depois da escala pronta
        amanha = hoje + timedelta(days=1)
        titular = Servico.objects.filter(data=amanha, funcao__nome="Aluno de Dia", tipo="titular").select_related("aluno").first()
        Impedimento.objects.create(aluno=titular.aluno, tipo="dispensa_medica", inicio=amanha, fim=amanha + timedelta(days=2),
                                   documento="Atestado (exemplo)")
        livres = list(Aluno.objects.exclude(servicos__data__range=(hoje - timedelta(days=1), hoje + timedelta(days=4)))[:2])
        Impedimento.objects.create(aluno=livres[0], tipo="licenca", inicio=hoje, fim=hoje + timedelta(days=4), documento="BI (exemplo)")
        Impedimento.objects.create(aluno=livres[1], tipo="dispensa_medica", inicio=hoje + timedelta(days=3),
                                   fim=hoje + timedelta(days=5), documento="Atestado (exemplo)")

        # presença dos monitores nos últimos 10 dias
        for d in range(10, 0, -1):
            dia = hoje - timedelta(days=d)
            for i, m in enumerate(monitores_de_servico(dia)):
                n = d + i
                sit = "falta" if n % 9 == 0 else "atraso" if n % 6 == 0 else "presente"
                Presenca.objects.create(monitor=m, data=dia, situacao=sit)
        de_servico = monitores_de_servico(hoje)
        for m, sit in zip(de_servico, ["presente", "presente", "atraso"]):
            Presenca.objects.create(monitor=m, data=hoje, situacao=sit)
        # permuta amanhã: um monitor de serviço troca com um da outra grade
        de_amanha = [m for m in monitores_de_servico(amanha) if m.grade != "E"]
        outra = Monitor.objects.exclude(grade__in=[de_amanha[0].grade, "E"]).first()
        Permuta.objects.create(data=amanha, sai=de_amanha[0], entra=outra, motivo="Troca de serviço (exemplo)")

        # material
        itens = {}
        for tipo_nome, (pref, qtd, larg) in ITENS.items():
            tipo = TipoMaterial.objects.get(nome=tipo_nome)
            for i in range(1, qtd + 1):
                numero = f"{pref}-{i:0{larg}d}"
                itens[numero] = Item.objects.create(tipo=tipo, numero=numero)
        alunos = list(Aluno.objects.order_by("numero")[:6])
        for aluno, nums, dia in [(alunos[0], ["CB-0001", "TF-01"], hoje), (alunos[2], ["CB-0002", "AL-01"], hoje - timedelta(days=3)),
                                 (alunos[4], ["RD-01"], hoje)]:
            for n in nums:
                Cautela.objects.create(item=itens[n], aluno=aluno, retirada=momento(dia, 7, 10), entregue_por=de_servico[0])

        # usuários de demonstração, um por perfil
        adia_hoje = Servico.objects.filter(data=hoje, funcao__nome="Aluno de Dia", tipo="titular").select_related("aluno").first().aluno
        usuarios = {}
        for login, nome, perfil, staff, monitor, aluno in [
            ("capitao", "Capitão (demonstração)", COMANDO, False, None, None),
            ("cabo", "Cabo administrador (demonstração)", ADMINISTRADOR, True, None, None),
            ("monitor", "", MONITOR, False, de_servico[0], None),
            ("reserva", "Reserva de material (demonstração)", RESERVA, False, None, None),
            ("aluno", "", ALUNO, False, None, adia_hoje),
            ("aluno2", "", ALUNO, False, None, next(a for a in alunos[1:] if a.pk != adia_hoje.pk)),
        ]:
            u = User.objects.create_user(login, password=SENHA_DEMO, first_name=nome or str(monitor or aluno), is_staff=staff)
            u.groups.set([Group.objects.get(name=perfil)])
            Acesso.objects.create(usuario=u, monitor=monitor, aluno=aluno, deve_trocar_senha=False)
            usuarios[login] = u
        Delegacao.objects.create(
            delegante=usuarios["monitor"], usuario=usuarios["aluno"], acoes=["material", "impedimento"],
            funcao="Aluno de Dia", inicio=timezone.now(), fim=momento(hoje + timedelta(days=1), 8, 0),
        )

        registrar(None, "Dados de exemplo carregados", "sistema")
        self.stdout.write(self.style.SUCCESS(
            f"Dados de exemplo carregados: {Aluno.objects.count()} alunos, {len(mons)} monitores (nomes fictícios)."
        ))
        self.stdout.write(f"Usuários: capitao, cabo, monitor, reserva, aluno (Aluno de Dia, com delegação), aluno2 · senha: {SENHA_DEMO}")
        self.stdout.write(self.style.WARNING("Nunca use este comando no sistema real: ele apaga os dados."))
