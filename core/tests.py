"""Testa se todas as telas abrem e as ações principais funcionam."""

import io
from datetime import date

from django.contrib.auth.models import Group, User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from alunos.models import Aluno, Impedimento
from core.models import Configuracao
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
        for nome in ["painel", "escala", "monitores", "alunos", "material", "registro", "relatorio", "importar", "acessos"]:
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
        self.assertContains(r, "DM (Dispensa Médica)")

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
        regras.gerar_dia(dia, modelo=ModeloEscala.objects.get(nome="Dia útil · Parque da Cidade"))
        r = self.client.get(reverse("escala_xlsx"), {"data": dia.isoformat()})
        self.assertEqual(r.status_code, 200)
        wb = load_workbook(io.BytesIO(r.content))
        textos = " ".join(str(c.value) for row in wb.active.iter_rows() for c in row if c.value)
        self.assertRegex(textos, r"DISPOSITIVO [123] DE ORGANIZAÇÃO DA TROPA")
        self.assertIn("ALUNO DE DIA DA 2ª CIA", textos)
        self.assertIn("MANUTENÇÃO DO CFAP", textos)


class DadosDaPaginaTest(TestCase):
    """Importar › Dados da página: traz alunos, alterações, escalas e ajustes da página online."""

    def setUp(self):
        call_command("configurar_inicial", stdout=io.StringIO())
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))
        self.dados = {
            "formato": "cfap-escalas-pagina", "versao": 1, "exportado_em": "2026-12-02T10:00:00Z",
            "config": {"escalante": "SD PM ESCALANTE", "assinante": "FULANO - CAP QOPM", "dispModo": "descendo",
                       "dispRefData": "2026-12-02", "dispRefN": 1, "turma": "CFP 2026/2027",
                       "companhias": "2ª CIA: 6-10\n3ª CIA: 11-15"},
            "alunos": [[601, "ARAÚJO", 1], [602, "BARBOSA", 1], [701, "CAMPOS", 1], [1101, "DIAS", 0]],
            "impedimentos": [{"id": "x", "n": 602, "tipo": "DM", "det": "atestado", "ini": "2026-12-01", "fim": "2026-12-05"}],
            "escalas": {"2026-12-02": {"data": "2026-12-02", "modelo": "util", "disp": 1, "situacao": "publicada",
                                       "oficial": "2º TEN EXEMPLO", "adjunto": "",
                                       "vagas": [{"cia": "2ª CIA", "f": "adia", "n": 601, "t": "tit", "v": 1},
                                                 {"cia": "2ª CIA", "f": "adia", "n": 701, "t": "sob", "v": 1},
                                                 {"cia": None, "f": "aux", "n": 9999, "t": "tit", "v": 1}],
                                       "manut": [{"local": "REFEITÓRIO", "p": 6}, {"local": "ANEXO I", "p": 7}]}},
            "brasoes": {},
        }

    def enviar(self):
        import json
        from django.core.files.uploadedfile import SimpleUploadedFile
        arq = SimpleUploadedFile("cfap-dados.json", json.dumps(self.dados).encode(), "application/json")
        r = self.client.post(reverse("importar"), {"tipo": "pagina", "arquivo": arq})
        self.assertContains(r, "Confirmar e trazer os dados")
        return self.client.post(reverse("importar"), {"tipo": "pagina_confirmar"}, follow=True)

    def test_traz_tudo_e_nao_duplica(self):
        from escalas.models import EscalaDia, Manutencao, Servico
        r = self.enviar()
        self.assertContains(r, "Dados da página trazidos: 4 alunos novos")
        self.assertContains(r, "1 vaga(s) tinham aluno que não está na lista")
        self.assertEqual(Aluno.objects.get(numero=601).pelotao.companhia.nome, "2ª CIA")
        self.assertFalse(Aluno.objects.get(numero=1101).ativo)
        self.assertEqual(Impedimento.objects.get().tipo, "dispensa_medica")
        e = EscalaDia.objects.get(data=date(2026, 12, 2))
        self.assertEqual((e.situacao, e.dispositivo, e.oficial_dia), ("publicada", 1, "2º TEN EXEMPLO"))
        self.assertEqual(Servico.objects.get(data=e.data, tipo="sobreaviso").aluno.numero, 701)
        self.assertEqual(Manutencao.objects.filter(data=e.data).count(), 2)
        self.assertEqual(Configuracao.atual().escalante, "SD PM ESCALANTE")
        # o dia seguinte continua o rodízio: o sobreaviso de ontem (701) vira titular
        from escalas import regras
        regras.gerar_dia(date(2026, 12, 3))
        from escalas.models import Funcao
        adia = Funcao.objects.get(nome="Aluno de Dia")
        self.assertEqual(Servico.objects.get(data=date(2026, 12, 3), funcao=adia, companhia__nome="2ª CIA",
                                             tipo="titular").aluno.numero, 701)
        # enviar de novo não duplica nem muda o dia existente
        r = self.enviar()
        self.assertContains(r, "1 dias já existiam")
        self.assertEqual(Impedimento.objects.count(), 1)
        self.assertEqual(Servico.objects.filter(data=e.data).count(), 3)

    def test_arquivo_errado(self):
        from django.core.files.uploadedfile import SimpleUploadedFile
        r = self.client.post(reverse("importar"), {"tipo": "pagina", "arquivo": SimpleUploadedFile("x.json", b'{"a":1}')}, follow=True)
        self.assertContains(r, "não é a cópia dos dados da página")

    def test_app_instalavel(self):
        r = self.client.get("/manifest.webmanifest")
        self.assertEqual(r.json()["display"], "standalone")
        self.assertEqual(self.client.get("/sw.js")["Content-Type"], "application/javascript")
        self.assertContains(self.client.get(reverse("painel")), 'rel="manifest"')


class CopiasTest(TestCase):
    """Cópia de segurança: a do dia é feita sozinha, guarda só os últimos dias e o administrador baixa."""

    def setUp(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        from unittest import mock

        from core import copias as cp

        self.tmp = Path(tempfile.mkdtemp())
        self.db = self.tmp / "db.sqlite3"
        con = sqlite3.connect(self.db)
        con.execute("create table t (x text)")
        con.execute("insert into t values ('escala')")
        con.commit()
        con.close()
        p = mock.patch.object(cp, "banco", return_value=self.db)
        p.start()
        self.addCleanup(p.stop)
        cp._feita_em["dia"] = None
        self.addCleanup(lambda: cp._feita_em.update(dia=None))
        self.cp = cp
        call_command("configurar_inicial", stdout=io.StringIO())
        self.user = User.objects.create_user("adm", password="x")
        self.user.groups.add(Group.objects.get(name="Administrador"))

    def tearDown(self):
        import shutil
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_copia_do_dia_e_limpeza(self):
        import sqlite3
        from datetime import timedelta
        for k in range(20):
            self.cp._feita_em["dia"] = None
            self.cp.copia_do_dia(date(2026, 12, 1) + timedelta(days=k))
        nomes = [c["nome"] for c in self.cp.lista()]
        self.assertEqual(len(nomes), self.cp.DIAS_GUARDADOS)
        self.assertEqual(nomes[0], "cfap-2026-12-20.sqlite3")
        con = sqlite3.connect(self.tmp / "copias" / nomes[0])
        self.assertEqual(con.execute("select x from t").fetchone()[0], "escala")
        con.close()

    def test_nao_refaz_no_mesmo_dia(self):
        self.assertIsNotNone(self.cp.copia_do_dia(date(2026, 12, 12)))
        self.assertIsNone(self.cp.copia_do_dia(date(2026, 12, 12)))

    def test_tela_e_downloads(self):
        self.client.force_login(self.user)
        r = self.client.get(reverse("copias"))
        self.assertContains(r, "Baixar cópia de agora")
        r = self.client.get(reverse("copias") + "?baixar=agora")
        self.assertEqual(r.status_code, 200)
        self.assertTrue(r.content.startswith(b"SQLite format 3"))
        nome = self.cp.lista()[0]["nome"]
        r = self.client.get(reverse("copias") + "?baixar=" + nome)
        self.assertEqual(r.status_code, 200)
        self.assertEqual(self.client.get(reverse("copias") + "?baixar=../db.sqlite3").status_code, 404)

    def test_so_administrador(self):
        u = User.objects.create_user("mon", password="x")
        u.groups.add(Group.objects.get(name="Monitor"))
        self.client.force_login(u)
        r = self.client.get(reverse("copias") + "?baixar=agora")
        self.assertEqual(r.status_code, 302)
