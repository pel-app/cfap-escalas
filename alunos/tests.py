"""Testes das alterações dos alunos (DM, fora do CFAP, licença...). Rode com:  python manage.py test"""

from datetime import date, timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from escalas import regras

from .alteracoes import ler_lista
from .models import Aluno, Impedimento, Pelotao

HOJE = date(2026, 12, 1)


def silencio():
    return open("/dev/null", "w")


class AlteracoesTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=silencio())
        for pel in Pelotao.objects.all():
            for i in range(1, 6):
                Aluno.objects.create(numero=pel.numero * 100 + i, nome_guerra=f"NOME{pel.numero}_{i}", pelotao=pel)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        self.ativos = {a.numero: a for a in Aluno.objects.all()}

    def test_ler_lista_colada(self):
        texto = ("AL SD PM 1001 NOME10_1 DM até 02/12\n1101 fora do CFAP 01/12 a 05/12\n701 licença 3 dias\n"
                 "2201 missão curso de tiro 03/12\n99999 férias\nlinha sem número")
        l = ler_lista(texto, HOJE, self.ativos)
        self.assertEqual((l[0]["numero"], l[0]["tipo"], l[0]["inicio"], l[0]["fim"]), (1001, "dispensa_medica", HOJE, date(2026, 12, 2)))
        self.assertEqual(l[0]["detalhe"], "")  # o nome do aluno não vira detalhe
        self.assertEqual((l[1]["tipo"], l[1]["fim"]), ("fora_cfap", date(2026, 12, 5)))
        self.assertEqual((l[2]["tipo"], l[2]["fim"]), ("licenca", date(2026, 12, 3)))  # 3 dias = 01, 02 e 03
        self.assertEqual((l[3]["tipo"], l[3]["inicio"], l[3]["detalhe"]), ("missao", date(2026, 12, 3), "CURSO TIRO"))
        self.assertTrue(l[4]["erro"])
        self.assertTrue(l[5]["erro"])

    def test_colado_do_whatsapp(self):
        texto = ("[01/12/2026 08:15:22] Xerife 21º Pel: 2101 DM 01/12 a 03/12\n"
                 "[01/12/2026 08:16] Xerife 21º Pel: *2102* fora do CFAP 02/12\n"
                 "01/12/2026 09:02 - Xerife 22º: 2201 e 2202 DM hoje\n"
                 "01/12/2026 09:03 - Xerife 22º: <Mídia oculta>\n"
                 "01/12/2026 09:05 - Xerife 23º: 2301 licença 3 dias (casamento)\n"
                 "2401 missão amanhã")
        l = ler_lista(texto, HOJE, self.ativos)
        self.assertEqual([x["numero"] for x in l], [2101, 2102, 2201, 2202, 2301, 2401])
        self.assertEqual((l[0]["tipo"], l[0]["inicio"], l[0]["fim"]), ("dispensa_medica", HOJE, date(2026, 12, 3)))
        self.assertEqual((l[1]["tipo"], l[1]["inicio"], l[1]["fim"]), ("fora_cfap", date(2026, 12, 2), date(2026, 12, 2)))
        self.assertEqual((l[2]["tipo"], l[3]["tipo"], l[3]["fim"]), ("dispensa_medica", "dispensa_medica", HOJE))
        self.assertEqual((l[4]["tipo"], l[4]["fim"], l[4]["detalhe"]), ("licenca", date(2026, 12, 3), "CASAMENTO"))
        self.assertEqual((l[5]["tipo"], l[5]["inicio"]), ("missao", date(2026, 12, 2)))
        self.assertFalse(any("XERIFE" in x["detalhe"] for x in l))
        self.assertFalse(any(x["erro"] for x in l))

    def test_quantos_dias_e_pode_a_partir_de(self):
        self.client.post(reverse("impedimento_registrar"), {
            "data": HOJE.isoformat(), "numero": "1001", "tipo": "dispensa_medica", "inicio": HOJE.isoformat(), "dias": "3"})
        imp = Impedimento.objects.get()
        self.assertEqual(imp.fim, date(2026, 12, 3))
        self.assertEqual(imp.motivo, "DM até 03/12 (pode a partir de 05/12)")  # 04/12 é o dia a mais
        p = regras.Planejador(HOJE, HOJE + timedelta(days=5))
        self.assertTrue(p.situacao(imp.aluno_id, date(2026, 12, 3)).bloqueado)     # último dia: bloqueado
        self.assertTrue(p.situacao(imp.aluno_id, date(2026, 12, 4)).bloqueado)     # dia a mais: ainda fora
        self.assertFalse(p.situacao(imp.aluno_id, date(2026, 12, 5)).bloqueado)    # volta à escala

    def test_registrar_lista_conferida(self):
        r = self.client.post(reverse("alteracoes_lista"), {"data": HOJE.isoformat(), "texto": "1001 DM até 02/12\n99999 férias"})
        self.assertContains(r, "Conferir alterações")
        self.assertEqual(Impedimento.objects.count(), 0)  # só a prévia
        self.client.post(reverse("alteracoes_lista"), {
            "data": HOJE.isoformat(), "acao": "salvar", "total": "2",
            "marcar_0": "1", "numero_0": "1001", "tipo_0": "dispensa_medica", "detalhe_0": "",
            "inicio_0": "2026-12-01", "fim_0": "2026-12-02",
            "numero_1": "99999", "tipo_1": "ferias", "inicio_1": "2026-12-01", "fim_1": "2026-12-01"})
        self.assertEqual(list(Impedimento.objects.values_list("aluno__numero", flat=True)), [1001])

    def test_voltou_hoje(self):
        aluno = Aluno.objects.get(numero=1001)
        imp = Impedimento.objects.create(aluno=aluno, tipo="fora_cfap", inicio=HOJE - timedelta(days=2), fim=HOJE + timedelta(days=5))
        self.client.post(reverse("impedimento_voltou", args=[imp.pk]), {"data": HOJE.isoformat()})
        imp.refresh_from_db()
        self.assertEqual(imp.fim, HOJE - timedelta(days=1))
        # hoje é o dia a mais; amanhã já pode
        self.assertTrue(regras.Planejador(HOJE).situacao(aluno.pk, HOJE).bloqueado)
        self.assertFalse(regras.Planejador(HOJE).situacao(aluno.pk, HOJE + timedelta(days=1)).bloqueado)

    def test_dia_a_mais_depois_da_alteracao(self):
        aluno = Aluno.objects.get(numero=1001)
        Impedimento.objects.create(aluno=aluno, tipo="dispensa_medica", inicio=HOJE, fim=HOJE + timedelta(days=2))
        p = regras.Planejador(HOJE, HOJE + timedelta(days=5))
        self.assertTrue(p.situacao(aluno.pk, HOJE + timedelta(days=2)).bloqueado)     # último dia da DM
        s = p.situacao(aluno.pk, HOJE + timedelta(days=3))                            # dia a mais
        self.assertTrue(s.bloqueado)
        self.assertIn("Dia a mais", s.motivo)
        self.assertFalse(p.situacao(aluno.pk, HOJE + timedelta(days=4)).bloqueado)    # volta à escala

    def test_tela_mostra_indisponiveis(self):
        Impedimento.objects.create(aluno=Aluno.objects.get(numero=1001), tipo="luto", inicio=HOJE, fim=HOJE)
        r = self.client.get(reverse("alunos"), {"data": HOJE.isoformat()})
        self.assertContains(r, "Indisponíveis em 01/12")
        self.assertContains(r, "Luto / núpcias")
