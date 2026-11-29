"""Testes das regras da escala. Rode com:  python manage.py test"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from alunos.models import Aluno, Impedimento, Pelotao

from . import regras
from .models import EscalaDia, Funcao, Manutencao, Servico

SEGUNDA = date(2026, 3, 9)  # uma segunda-feira


def silencio():
    return open("/dev/null", "w")


class RegrasEscalaTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        for pel in Pelotao.objects.all():
            for i in range(1, 13):
                Aluno.objects.create(numero=pel.numero * 100 + i, nome_guerra=f"AL{pel.numero}_{i}", pelotao=pel)
        self.adia = Funcao.objects.get(nome="Aluno de Dia")
        self.baliz = Funcao.objects.get(nome="Balizador")

    def titulares(self, dia, funcao):
        return list(Servico.objects.filter(data=dia, funcao=funcao, tipo="titular").order_by("companhia__ordem", "vaga"))

    def test_dia_util_tem_todas_as_secoes(self):
        regras.gerar_dia(SEGUNDA)
        e = EscalaDia.objects.get(data=SEGUNDA)
        self.assertEqual(e.modelo.nome, "Dia útil")
        self.assertEqual(len(self.titulares(SEGUNDA, self.adia)), 5)  # 2ª a 6ª CIA
        self.assertEqual(len(self.titulares(SEGUNDA, self.baliz)), 8)
        self.assertTrue(Manutencao.objects.filter(data=SEGUNDA).exists())
        self.assertEqual(regras.vagas_abertas(SEGUNDA), 0)

    def test_domingo_usa_modelo_reduzido(self):
        domingo = SEGUNDA + timedelta(days=6)
        regras.gerar_dia(domingo)
        self.assertEqual(EscalaDia.objects.get(data=domingo).modelo.nome, "Domingo e feriado")
        self.assertFalse(Servico.objects.filter(data=domingo, funcao=self.baliz).exists())
        self.assertFalse(Manutencao.objects.filter(data=domingo).exists())

    def test_aluno_de_dia_e_da_propria_companhia(self):
        regras.gerar_dia(SEGUNDA)
        for s in Servico.objects.filter(data=SEGUNDA, funcao=self.adia).select_related("aluno__pelotao"):
            self.assertEqual(s.aluno.pelotao.companhia_id, s.companhia_id)

    def test_sobreaviso_de_hoje_e_titular_de_amanha(self):
        regras.gerar_dia(SEGUNDA)
        regras.gerar_dia(SEGUNDA + timedelta(days=1))
        for s in Servico.objects.filter(data=SEGUNDA, tipo="sobreaviso"):
            amanha = Servico.objects.get(data=SEGUNDA + timedelta(days=1), funcao=s.funcao, companhia=s.companhia, vaga=s.vaga, tipo="titular")
            self.assertEqual(amanha.aluno_id, s.aluno_id)

    def test_sobreaviso_impedido_nao_vira_titular(self):
        regras.gerar_dia(SEGUNDA)
        sob = Servico.objects.filter(data=SEGUNDA, funcao=self.adia, tipo="sobreaviso").first()
        terca = SEGUNDA + timedelta(days=1)
        Impedimento.objects.create(aluno=sob.aluno, tipo="dispensa_medica", inicio=terca, fim=terca)
        regras.gerar_dia(terca)
        tit = Servico.objects.get(data=terca, funcao=self.adia, companhia=sob.companhia, tipo="titular")
        self.assertNotEqual(tit.aluno_id, sob.aluno_id)
        self.assertEqual(tit.aluno.pelotao.companhia_id, sob.companhia_id)

    def test_rodizio_passa_para_o_proximo_pelotao(self):
        regras.gerar_periodo(SEGUNDA, 5)
        sobs = [Servico.objects.get(data=SEGUNDA + timedelta(days=k), funcao=self.adia, companhia__nome="2ª CIA", tipo="sobreaviso").aluno.pelotao.numero
                for k in range(5)]
        self.assertEqual(len(set(sobs)), 5, f"pelotões repetidos no rodízio: {sobs}")

    def test_balizadores_do_mesmo_pelotao(self):
        regras.gerar_dia(SEGUNDA)
        pels = {s.aluno.pelotao_id for s in Servico.objects.filter(data=SEGUNDA, funcao=self.baliz).select_related("aluno")}
        self.assertEqual(len(pels), 1)

    def test_impedido_nao_e_escalado_nem_a_mao(self):
        a = Aluno.objects.get(numero=601)
        Impedimento.objects.create(aluno=a, tipo="licenca", inicio=SEGUNDA, fim=SEGUNDA + timedelta(days=10))
        regras.gerar_periodo(SEGUNDA, 7)
        self.assertFalse(Servico.objects.filter(aluno=a).exists())
        vaga = Servico.objects.filter(data=SEGUNDA, funcao=self.adia).first()
        ok, msg = regras.definir_vaga(vaga, a)
        self.assertFalse(ok)
        self.assertIn("Licença", msg)

    def test_um_aluno_por_dia(self):
        regras.gerar_dia(SEGUNDA)
        ids = list(Servico.objects.filter(data=SEGUNDA, aluno__isnull=False).values_list("aluno", flat=True))
        self.assertEqual(len(ids), len(set(ids)))

    def test_substituir_usa_sobreaviso_e_repoe(self):
        regras.gerar_dia(SEGUNDA)
        tit = Servico.objects.filter(data=SEGUNDA, funcao=self.adia, tipo="titular").select_related("aluno__pelotao", "funcao", "companhia").first()
        sob = Servico.objects.get(data=SEGUNDA, funcao=self.adia, companhia=tit.companhia, tipo="sobreaviso")
        reserva, saindo = sob.aluno, tit.aluno
        Impedimento.objects.create(aluno=saindo, tipo="dispensa_medica", inicio=SEGUNDA, fim=SEGUNDA)
        ok, _ = regras.substituir(tit)
        self.assertTrue(ok)
        tit.refresh_from_db()
        sob.refresh_from_db()
        self.assertEqual(tit.aluno, reserva)
        self.assertIsNotNone(sob.aluno)
        self.assertNotEqual(sob.aluno, reserva)
        self.assertEqual(regras.conflitos(SEGUNDA), [])

    def test_publicar_exige_escala_sem_indisponiveis(self):
        regras.gerar_dia(SEGUNDA)
        call_command("criar_perfis", stdout=silencio())
        u = User.objects.create_superuser("adm", password="x-segura-123")
        self.client.force_login(u)
        tit = Servico.objects.filter(data=SEGUNDA, funcao=self.adia, tipo="titular").first()
        Impedimento.objects.create(aluno=tit.aluno, tipo="missao", inicio=SEGUNDA, fim=SEGUNDA)
        self.client.post(reverse("escala_publicar"), {"data": SEGUNDA.isoformat()})
        self.assertEqual(EscalaDia.objects.get(data=SEGUNDA).situacao, "rascunho")
        regras.substituir(tit)
        self.client.post(reverse("escala_publicar"), {"data": SEGUNDA.isoformat()})
        self.assertEqual(EscalaDia.objects.get(data=SEGUNDA).situacao, "publicada")

    def test_documento_oficial(self):
        regras.gerar_dia(SEGUNDA)
        call_command("criar_perfis", stdout=silencio())
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        r = self.client.get(reverse("escala_documento"), {"data": SEGUNDA.isoformat()})
        self.assertContains(r, "ESCALA DE EXPEDIENTE E SERVIÇO INTERNO CFP")
        self.assertContains(r, "ALUNO DE DIA DA 2ª CIA")
        self.assertContains(r, "SEGUNDA-FEIRA")
        self.assertContains(r, "MANUTENÇÃO DO CFAP")
