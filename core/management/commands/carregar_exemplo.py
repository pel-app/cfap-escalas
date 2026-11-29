"""Preenche o banco com dados FICTÍCIOS para demonstração e testes.
APAGA monitores, alunos, escalas e cautelas existentes.

    python manage.py carregar_exemplo
"""

from datetime import datetime, time, timedelta

from django.core.management import call_command
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from alunos.models import Aluno, Impedimento
from core.models import Configuracao, RegistroAlteracao, registrar
from escalas import regras
from escalas.models import Funcao, Servico
from materiais.models import Cautela, Item, TipoMaterial
from monitores.models import Monitor, Presenca, grade_do_dia

MONITORES_A = ["Almeida", "Barros", "Cardoso", "Duarte", "Esteves", "Farias"]
MONITORES_B = ["Gomes", "Henriques", "Lacerda", "Machado", "Nogueira", "Paiva"]
POSTOS = ["3º Sgt PM", "Cb PM", "Cb PM", "Sd PM", "Sd PM", "Sd PM"]
ALUNOS = ["Ribeiro", "Ronaldo", "Santos", "Teixeira", "Vieira", "Xavier", "Andrade", "Bastos",
          "Coelho", "Dantas", "Freitas", "Guedes", "Lima", "Moraes", "Neves", "Oliveira",
          "Pacheco", "Queiroz", "Rocha", "Siqueira", "Tavares", "Uchoa", "Viana", "Zanetti"]
ITENS = {"Colete balístico": ("CB", 12, 4), "Tonfa": ("TF", 10, 2), "Algema": ("AL", 8, 2),
         "Rádio HT": ("RD", 4, 2), "Lanterna": ("LT", 4, 2)}


SENHA_DEMO = "demo-cfap-2026"


def momento(dia, h, m):
    return timezone.make_aware(datetime.combine(dia, time(h, m)))


class Command(BaseCommand):
    help = "Apaga os dados operacionais e carrega dados fictícios de demonstração."

    @transaction.atomic
    def handle(self, *args, **opts):
        call_command("configurar_inicial", stdout=self.stdout)
        Cautela.objects.all().delete()
        Item.objects.all().delete()
        Servico.objects.all().delete()
        Impedimento.objects.all().delete()
        Aluno.objects.all().delete()
        Presenca.objects.all().delete()
        Monitor.objects.all().delete()
        RegistroAlteracao.objects.all().delete()

        hoje = timezone.localdate()
        cfg = Configuracao.atual()
        cfg.data_referencia_grade_a = hoje
        cfg.save()

        mons = [Monitor.objects.create(posto=POSTOS[i], nome_guerra=n, grade="A") for i, n in enumerate(MONITORES_A)]
        mons += [Monitor.objects.create(posto=POSTOS[i], nome_guerra=n, grade="B") for i, n in enumerate(MONITORES_B)]

        # presença dos últimos 14 dias
        for k in range(14, 0, -1):
            dia = hoje - timedelta(days=k)
            g = grade_do_dia(dia)
            for i, m in enumerate([m for m in mons if m.grade == g]):
                n = k + i
                sit = "falta" if n % 9 == 0 else "atraso" if n % 6 == 0 else "dispensado" if n % 11 == 0 else "presente"
                Presenca.objects.create(monitor=m, data=dia, situacao=sit)
        de_servico = [m for m in mons if m.grade == grade_do_dia(hoje)]
        for m, sit in zip(de_servico, ["presente", "presente", "presente", "atraso"]):
            Presenca.objects.create(monitor=m, data=hoje, situacao=sit)

        alunos = {n: Aluno.objects.create(numero=101 + i, nome_guerra=n, pelotao="1º Pel" if i < 12 else "2º Pel")
                  for i, n in enumerate(ALUNOS)}

        Impedimento.objects.create(aluno=alunos["Ronaldo"], tipo="dispensa_medica", inicio=hoje - timedelta(days=1),
                                   fim=hoje + timedelta(days=2), documento="Atestado 0457/NAS")
        Impedimento.objects.create(aluno=alunos["Freitas"], tipo="licenca", inicio=hoje,
                                   fim=hoje + timedelta(days=4), documento="BI nº 212")

        for k in range(-6, 2):
            regras.gerar_dia(hoje + timedelta(days=k))

        # Situação real: o aluno Lima já estava escalado amanhã quando saiu a missão externa.
        amanha = hoje + timedelta(days=1)
        lima = alunos["Lima"]
        Servico.objects.filter(data=amanha, aluno=lima).update(aluno=None)
        Servico.objects.filter(data=amanha, funcao__nome="Aluno de Dia", vaga=1).update(aluno=lima)
        Impedimento.objects.create(aluno=lima, tipo="missao", inicio=amanha, fim=amanha, documento="Ordem de serviço 88")
        Impedimento.objects.create(aluno=alunos["Oliveira"], tipo="dispensa_medica", inicio=hoje + timedelta(days=3),
                                   fim=hoje + timedelta(days=5), documento="Atestado 0461/NAS")

        itens = {}
        for tipo_nome, (pref, qtd, larg) in ITENS.items():
            tipo = TipoMaterial.objects.get(nome=tipo_nome)
            for i in range(1, qtd + 1):
                numero = f"{pref}-{i:0{larg}d}"
                itens[numero] = Item.objects.create(tipo=tipo, numero=numero)

        def cautela(aluno, numero, dia, h, m, monitor, devolucao=None):
            Cautela.objects.create(item=itens[numero], aluno=alunos[aluno], retirada=momento(dia, h, m),
                                   entregue_por=monitor, devolucao=devolucao)

        cautela("Ribeiro", "CB-0001", hoje, 7, 10, mons[1])
        cautela("Ribeiro", "TF-01", hoje, 7, 10, mons[1])
        cautela("Teixeira", "CB-0002", hoje - timedelta(days=3), 7, 25, mons[7])
        cautela("Teixeira", "AL-01", hoje - timedelta(days=3), 7, 25, mons[7])
        cautela("Xavier", "RD-01", hoje, 6, 55, mons[0])
        cautela("Santos", "CB-0003", hoje - timedelta(days=2), 7, 0, mons[8],
                devolucao=momento(hoje - timedelta(days=1), 18, 40))

        # usuários de demonstração, um por perfil
        from django.contrib.auth.models import Group, User

        from core.permissoes import ADMINISTRADOR, COMANDO, MONITOR, RESERVA

        from acessos.models import Acesso, Delegacao
        from core.permissoes import ALUNO

        User.objects.filter(acesso__aluno__isnull=False).delete()
        Delegacao.objects.all().delete()
        usuarios = {}
        de_hoje = {s.funcao.nome: s.aluno for s in Servico.objects.filter(data=hoje, vaga=1).select_related("funcao", "aluno")}
        for login, nome, perfil, staff, monitor, aluno in [
            ("capitao", "Capitão (demonstração)", COMANDO, False, None, None),
            ("cabo", "Cabo administrador (demonstração)", ADMINISTRADOR, True, None, None),
            ("monitor", "", MONITOR, False, de_servico[1], None),
            ("reserva", "Reserva de material (demonstração)", RESERVA, False, None, None),
            ("aluno", "", ALUNO, False, None, de_hoje.get("Aluno de Dia")),
            ("aluno2", "", ALUNO, False, None, alunos["Ronaldo"]),
        ]:
            u, _ = User.objects.get_or_create(username=login)
            u.first_name, u.is_staff, u.is_superuser = nome or str(monitor or aluno), staff, False
            u.set_password(SENHA_DEMO)
            u.save()
            u.groups.set([Group.objects.get(name=perfil)])
            Acesso.objects.update_or_create(usuario=u, defaults={"monitor": monitor, "aluno": aluno, "deve_trocar_senha": False})
            usuarios[login] = u

        # o monitor delegou ao Aluno de Dia de hoje o registro de material e de atestados
        Delegacao.objects.create(
            delegante=usuarios["monitor"], usuario=usuarios["aluno"], acoes=["material", "impedimento"],
            funcao="Aluno de Dia", inicio=timezone.now(), fim=momento(hoje + timedelta(days=1), 8, 0),
        )

        registrar(None, "Dados de exemplo carregados")
        self.stdout.write(self.style.SUCCESS("Dados de exemplo carregados (nomes e registros fictícios)."))
        self.stdout.write(f"Usuários de demonstração: capitao, cabo, monitor, reserva, aluno (Aluno de Dia, com delegação), aluno2 · senha: {SENHA_DEMO}")
        self.stdout.write(self.style.WARNING("Nunca use este comando no sistema real: ele apaga os dados."))
