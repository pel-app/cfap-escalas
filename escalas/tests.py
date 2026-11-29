"""Testes das regras da escala. Rode com:  python manage.py test"""

from datetime import date, timedelta

from django.core.management import call_command
from django.test import TestCase

from alunos.models import Aluno, Impedimento
from core.models import Configuracao

from . import regras
from .models import Funcao, Servico

DIA = date(2026, 3, 10)


class RegrasEscalaTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=open("/dev/null", "w"))
        self.alunos = [Aluno.objects.create(numero=100 + i, nome_guerra=f"Aluno{i}") for i in range(20)]
        self.adia = Funcao.objects.get(nome="Aluno de Dia")
        self.sobreaviso = Funcao.objects.get(nome="Sobreaviso")
        self.total_vagas = sum(f.vagas for f in Funcao.objects.all())

    def test_gera_todas_as_vagas(self):
        regras.gerar_dia(DIA)
        self.assertEqual(Servico.objects.filter(data=DIA).count(), self.total_vagas)
        self.assertEqual(regras.vagas_abertas(DIA), 0)

    def test_aluno_impedido_nao_e_escalado(self):
        impedido = self.alunos[0]
        Impedimento.objects.create(aluno=impedido, tipo="dispensa_medica", inicio=DIA, fim=DIA)
        regras.gerar_dia(DIA)
        self.assertFalse(Servico.objects.filter(data=DIA, aluno=impedido).exists())

    def test_escolha_manual_de_impedido_e_bloqueada(self):
        impedido = self.alunos[0]
        Impedimento.objects.create(aluno=impedido, tipo="licenca", inicio=DIA, fim=DIA + timedelta(days=2))
        ok, msg = regras.definir_vaga(DIA, self.adia, 1, impedido)
        self.assertFalse(ok)
        self.assertIn("Licença", msg)

    def test_respeita_folga_minima(self):
        Configuracao.atual()  # folga padrão = 2
        regras.gerar_dia(DIA)
        regras.gerar_dia(DIA + timedelta(days=1))
        dia1 = set(Servico.objects.filter(data=DIA, funcao__sobreaviso=False).values_list("aluno", flat=True))
        dia2 = set(Servico.objects.filter(data=DIA + timedelta(days=1), funcao__sobreaviso=False).values_list("aluno", flat=True))
        self.assertFalse(dia1 & dia2, "Aluno tirou serviço em dias seguidos")

    def test_rodizio_distribui_servicos(self):
        regras.gerar_periodo(DIA, 10)
        contagem = {}
        for aluno_id in Servico.objects.filter(funcao__sobreaviso=False).values_list("aluno", flat=True):
            contagem[aluno_id] = contagem.get(aluno_id, 0) + 1
        self.assertLessEqual(max(contagem.values()) - min(contagem.values()), 2)

    def test_substituir_usa_sobreaviso_e_repoe_reserva(self):
        regras.gerar_dia(DIA)
        servico = Servico.objects.get(data=DIA, funcao=self.adia, vaga=1)
        saindo = servico.aluno
        reserva = Servico.objects.filter(data=DIA, funcao=self.sobreaviso).order_by("vaga").first().aluno
        Impedimento.objects.create(aluno=saindo, tipo="missao", inicio=DIA, fim=DIA)

        ok, _ = regras.substituir(servico)
        self.assertTrue(ok)
        servico.refresh_from_db()
        self.assertEqual(servico.aluno, reserva)
        # sobreaviso continua completo e sem o aluno que saiu
        sobreaviso = Servico.objects.filter(data=DIA, funcao=self.sobreaviso)
        self.assertTrue(all(s.aluno_id for s in sobreaviso))
        self.assertNotIn(saindo.pk, [s.aluno_id for s in Servico.objects.filter(data=DIA)])

    def test_conflito_aparece_quando_impedimento_chega_depois(self):
        regras.gerar_dia(DIA)
        escalado = Servico.objects.get(data=DIA, funcao=self.adia, vaga=1).aluno
        Impedimento.objects.create(aluno=escalado, tipo="dispensa_medica", inicio=DIA, fim=DIA)
        problemas = regras.conflitos(DIA)
        self.assertEqual(len(problemas), 1)
        self.assertEqual(problemas[0]["nivel"], "bloqueio")
