"""Testa se todas as telas abrem e as ações principais funcionam."""

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from materiais.models import Cautela, Item
from monitores.models import Monitor, Presenca


class TelasTest(TestCase):
    def setUp(self):
        call_command("carregar_exemplo", stdout=open("/dev/null", "w"))
        self.user = User.objects.create_user("teste", password="senha-teste-123", is_staff=True)
        self.user.groups.add(Group.objects.get(name="Administrador"))
        self.client.force_login(self.user)

    def test_login_obrigatorio(self):
        self.client.logout()
        r = self.client.get(reverse("painel"))
        self.assertEqual(r.status_code, 302)

    def test_todas_as_telas_abrem(self):
        for nome in ["painel", "escala", "escala_documento", "monitores", "alunos", "material", "registro", "relatorio", "importar", "acessos"]:
            r = self.client.get(reverse(nome))
            self.assertEqual(r.status_code, 200, nome)

    def test_marcar_presenca(self):
        m = Monitor.objects.first()
        self.client.post(reverse("monitor_presenca", args=[m.pk]), {"situacao": "falta", "data": "2026-05-01"})
        self.assertEqual(Presenca.objects.get(monitor=m, data="2026-05-01").situacao, "falta")

    def test_cautelar_e_devolver(self):
        livre = Item.objects.exclude(pk__in=Cautela.objects.filter(devolucao__isnull=True).values("item")).first()
        aluno_id = Cautela.objects.first().aluno_id
        self.client.post(reverse("material_cautelar"), {"aluno": aluno_id, "itens": [livre.pk]})
        c = Cautela.objects.get(item=livre, devolucao__isnull=True)
        self.client.post(reverse("material_devolver", args=[c.pk]))
        c.refresh_from_db()
        self.assertIsNotNone(c.devolucao)

    def test_ficha_do_aluno(self):
        from alunos.models import Aluno

        from alunos.models import Impedimento

        a = Impedimento.objects.filter(tipo="dispensa_medica").first().aluno
        r = self.client.get(reverse("aluno_ficha", args=[a.pk]))
        self.assertContains(r, "Dispensa médica")

    def test_registro_filtra_por_tipo(self):
        r = self.client.get(reverse("registro"), {"categoria": "material"})
        self.assertEqual(r.status_code, 200)
        self.assertTrue(all(x.categoria == "material" for x in r.context["pagina"]))


class PerfisTest(TestCase):
    """O capitão (Comando) vê tudo, mas não consegue alterar nada."""

    def setUp(self):
        call_command("carregar_exemplo", stdout=open("/dev/null", "w"))

    def entrar(self, login):
        self.client.force_login(User.objects.get(username=login))

    def test_comando_ve_todas_as_telas(self):
        self.entrar("capitao")
        for nome in ["painel", "escala", "monitores", "alunos", "material", "registro", "relatorio"]:
            self.assertEqual(self.client.get(reverse(nome)).status_code, 200, nome)

    def test_comando_nao_altera(self):
        from escalas.models import Servico

        self.entrar("capitao")
        antes = Servico.objects.count()
        from django.utils import timezone
        self.client.post(reverse("escala_apagar"), {"data": timezone.localdate().isoformat()})
        self.client.post(reverse("escala_gerar"), {"data": "2030-01-01"})
        self.assertEqual(Servico.objects.count(), antes)
        m = Monitor.objects.first()
        self.client.post(reverse("monitor_presenca", args=[m.pk]), {"situacao": "falta", "data": "2030-01-01"})
        self.assertFalse(Presenca.objects.filter(data="2030-01-01").exists())

    def test_reserva_so_mexe_em_material(self):
        from escalas.models import Servico

        self.entrar("reserva")
        self.client.post(reverse("escala_gerar"), {"data": "2030-01-01"})
        self.assertFalse(Servico.objects.filter(data="2030-01-01").exists())
        livre = Item.objects.exclude(pk__in=Cautela.objects.filter(devolucao__isnull=True).values("item")).first()
        self.client.post(reverse("material_cautelar"), {"aluno": Cautela.objects.first().aluno_id, "itens": [livre.pk]})
        self.assertTrue(Cautela.objects.filter(item=livre, devolucao__isnull=True).exists())

    def test_monitor_nao_gera_escala_mas_marca_presenca(self):
        from escalas.models import Servico

        self.entrar("monitor")
        self.client.post(reverse("escala_gerar"), {"data": "2030-01-01"})
        self.assertFalse(Servico.objects.filter(data="2030-01-01").exists())
        m = Monitor.objects.first()
        self.client.post(reverse("monitor_presenca", args=[m.pk]), {"situacao": "presente", "data": "2030-01-01"})
        self.assertTrue(Presenca.objects.filter(data="2030-01-01").exists())

    def test_cabo_nao_vira_superusuario(self):
        self.entrar("cabo")
        cabo = User.objects.get(username="cabo")
        self.client.post(reverse("admin:auth_user_change", args=[cabo.pk]), {
            "username": "cabo", "is_active": "on", "is_staff": "on", "is_superuser": "on",
            "groups": [Group.objects.get(name="Administrador").pk],
        })
        cabo.refresh_from_db()
        self.assertFalse(cabo.is_superuser)

    def test_cadastro_pelo_admin_entra_no_registro(self):
        from core.models import RegistroAlteracao

        self.entrar("cabo")
        self.client.post(reverse("admin:monitores_monitor_add"), {"posto": "Sd PM", "nome_guerra": "Teste", "grade": "A", "ativo": "on"})
        self.assertTrue(RegistroAlteracao.objects.filter(categoria="cadastro", texto__contains="Teste").exists())


class ImportacaoTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=open("/dev/null", "w"))
        u = User.objects.create_user("adm", password="x-segura-123")
        u.groups.add(Group.objects.get(name="Administrador"))
        self.client.force_login(u)

    def test_importa_alunos_csv_e_deduz_pelotao(self):
        from django.core.files.uploadedfile import SimpleUploadedFile

        from alunos.models import Aluno
        csv = "NUMERO;NOME\n1018;yone\n602;manon\n;sem numero\n".encode()
        self.client.post(reverse("importar"), {"tipo": "alunos", "arquivo": SimpleUploadedFile("a.csv", csv)})
        a = Aluno.objects.get(numero=1018)
        self.assertEqual(a.nome_guerra, "YONE")
        self.assertEqual(a.pelotao.numero, 10)
        self.assertEqual(a.companhia.nome, "2ª CIA")
        self.assertEqual(Aluno.objects.count(), 2)

    def test_importa_monitores_xlsx(self):
        import io

        from django.core.files.uploadedfile import SimpleUploadedFile
        from openpyxl import Workbook
        wb = Workbook()
        wb.active.append(["POSTO", "NOME", "GRADE"])
        wb.active.append(["CB PM", "souza", "B"])
        wb.active.append(["3º SGT PM", "lima", "E"])
        buf = io.BytesIO()
        wb.save(buf)
        self.client.post(reverse("importar"), {"tipo": "monitores", "arquivo": SimpleUploadedFile("m.xlsx", buf.getvalue())})
        self.assertEqual(Monitor.objects.get(nome_guerra="SOUZA").grade, "B")
        self.assertEqual(Monitor.objects.get(nome_guerra="LIMA").posto, "3º Sgt PM")


class GradesMonitoresTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=open("/dev/null", "w"))

    def test_estilos_e_permuta(self):
        from datetime import date, timedelta

        from core.models import Configuracao
        from monitores.models import Permuta, grade_do_dia, monitores_de_servico

        cfg = Configuracao.atual()
        ref = date(2026, 3, 9)  # segunda
        cfg.data_referencia_grade_a, cfg.estilo_grade = ref, 3
        cfg.save()
        self.assertEqual([grade_do_dia(ref + timedelta(days=k)) for k in range(4)], ["A", "B", "C", "A"])
        a = Monitor.objects.create(posto="Sd PM", nome_guerra="A1", grade="A")
        b = Monitor.objects.create(posto="Sd PM", nome_guerra="B1", grade="B")
        e = Monitor.objects.create(posto="Sd PM", nome_guerra="E1", grade="E")
        self.assertEqual({m.pk for m in monitores_de_servico(ref)}, {a.pk, e.pk})
        self.assertNotIn(e.pk, {m.pk for m in monitores_de_servico(ref + timedelta(days=5))})  # sábado
        Permuta.objects.create(data=ref, sai=a, entra=b)
        self.assertEqual({m.pk for m in monitores_de_servico(ref)}, {b.pk, e.pk})


class DocumentosEManualTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=open("/dev/null", "w"))
        u = User.objects.create_user("adm", password="x-segura-123")
        u.groups.add(Group.objects.get(name="Administrador"))
        self.client.force_login(u)

    def test_extrai_alunos_no_formato_da_escala(self):
        from core.importacao import extrair_alunos
        texto = ("AL SD PM 602 MANON AL SD PM 606 ELYSSON\n"
                 "ALUNO DE DIA DA 2ª CIA 6° AO 10° PEL AL SD PM 1018 YONE AL SD PM 619 H. BORGES\n"
                 "AUXILIAR AO OFICIAL DE DIA: AL SD PM 2030 CARLOS DANIEL / SOBREAVISO: AL SD PM 1340 PATRICK DE MORAIS\n")
        achados = {r["numero"]: r["nome"] for r in extrair_alunos(texto)}
        self.assertEqual(achados, {602: "MANON", 606: "ELYSSON", 1018: "YONE", 619: "H. BORGES",
                                   2030: "CARLOS DANIEL", 1340: "PATRICK DE MORAIS"})

    def test_lista_simples_colada(self):
        from core.importacao import extrair_alunos
        achados = {r["numero"]: r["nome"] for r in extrair_alunos("1018 - Yone\n602 MANON\n")}
        self.assertEqual(achados, {1018: "YONE", 602: "MANON"})

    def test_documento_word_com_previa_e_confirmacao(self):
        import io
        import zipfile

        from django.core.files.uploadedfile import SimpleUploadedFile

        from alunos.models import Aluno
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", "<w:document><w:body><w:p><w:r><w:t>AL SD PM 1018 YONE</w:t></w:r></w:p>"
                                            "<w:p><w:r><w:t>AL SD PM 602 MANON</w:t></w:r></w:p></w:body></w:document>")
        r = self.client.post(reverse("importar"), {"tipo": "documento", "turma": "CFP",
                                                   "arquivo": SimpleUploadedFile("relacao.docx", buf.getvalue())})
        self.assertContains(r, "Conferir alunos encontrados")
        self.assertEqual(Aluno.objects.count(), 0)  # nada salvo antes de confirmar
        self.client.post(reverse("importar"), {"tipo": "confirmar", "sel": ["1018"], "nome_1018": "YONE SILVA"})
        self.assertEqual(list(Aluno.objects.values_list("numero", "nome_guerra")), [(1018, "YONE SILVA")])
        self.assertEqual(Aluno.objects.get().pelotao.numero, 10)

    def test_cadastro_e_edicao_manual(self):
        from alunos.models import Aluno
        self.client.post(reverse("aluno_cadastrar"), {"numero": "1519", "nome_guerra": "lino"})
        a = Aluno.objects.get(numero=1519)
        self.assertEqual((a.nome_guerra, a.pelotao.numero, a.companhia.nome), ("LINO", 15, "3ª CIA"))
        self.client.post(reverse("aluno_cadastrar"), {"numero": "1519", "nome_guerra": "outro"})
        self.assertEqual(Aluno.objects.count(), 1)  # não duplica
        self.client.post(reverse("aluno_editar", args=[a.pk]), {"numero": "1519", "nome_guerra": "R. LINO", "pelotao": "15"})
        a.refresh_from_db()
        self.assertEqual(a.nome_guerra, "R. LINO")
        self.assertFalse(a.ativo)  # caixa "ativo" desmarcada = desligado

    def test_monitor_nao_cadastra_aluno(self):
        from alunos.models import Aluno
        m = User.objects.create_user("mon", password="x-segura-123")
        m.groups.add(Group.objects.get(name="Monitor"))
        self.client.force_login(m)
        self.client.post(reverse("aluno_cadastrar"), {"numero": "1519", "nome_guerra": "lino"})
        self.assertFalse(Aluno.objects.exists())

    def test_escala_em_excel_modelo_dispositivo_3(self):
        import io
        from datetime import date

        from openpyxl import load_workbook

        from alunos.models import Aluno, Pelotao
        from escalas import regras
        from escalas.models import ModeloEscala
        for pel in Pelotao.objects.all():
            for i in range(1, 5):
                Aluno.objects.create(numero=pel.numero * 100 + i, nome_guerra=f"N{pel.numero}{i}", pelotao=pel)
        dia = date(2026, 3, 9)
        regras.gerar_dia(dia, modelo=ModeloEscala.objects.get(nome__contains="Dispositivo 3"))
        r = self.client.get(reverse("escala_xlsx"), {"data": dia.isoformat()})
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        textos = " ".join(str(c.value) for row in wb.active.iter_rows() for c in row if c.value)
        self.assertIn("DISPOSITIVO 3 DE ORGANIZAÇÃO DA TROPA", textos)
        self.assertIn("ALUNO DE DIA DA 2ª CIA", textos)
        self.assertIn("MANUTENÇÃO DO CFAP", textos)
