import json

from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse


class PaginaTests(TestCase):
    def setUp(self):
        self.adm = User.objects.create_superuser("adm", "a@x.invalid", "x")

    def post(self, nome, corpo):
        return self.client.post(reverse(nome), json.dumps(corpo), content_type="application/json")

    def test_pede_login(self):
        self.assertEqual(self.client.get("/").status_code, 302)
        self.assertEqual(self.client.get(reverse("pagina_api_dados")).status_code, 401)

    def test_pagina_sem_servico_externo(self):
        self.client.force_login(self.adm)
        html = self.client.get("/").content.decode()
        self.assertIn("ponte.js", html)
        self.assertIn("--cfap-azul", html)   # cores do brasão dentro da própria página
        self.assertNotIn("cdnjs.cloudflare.com", html)
        self.assertNotIn("fonts.googleapis.com/css2", html)

    def test_gravar_ler_apagar(self):
        self.client.force_login(self.adm)
        self.assertEqual(self.post("pagina_api_gravar", {"col": "escalas", "id": "2026-12-07", "dados": {"a": 1}}).status_code, 200)
        r = self.client.get(reverse("pagina_api_dados") + "?desde=0").json()
        self.assertEqual(r["docs"], [{"col": "escalas", "id": "2026-12-07", "dados": {"a": 1}, "apagado": False}])
        v = r["versao"]
        self.post("pagina_api_gravar", {"col": "escalas", "id": "2026-12-07", "dados": None})
        r2 = self.client.get(reverse("pagina_api_dados") + f"?desde={v}").json()
        self.assertTrue(r2["docs"][0]["apagado"])
        self.assertEqual(self.client.get(reverse("pagina_api_dados")).json()["docs"], [])
        self.assertEqual(self.post("pagina_api_gravar", {"col": "outra", "id": "x", "dados": 1}).status_code, 400)

    def test_somente_consulta_nao_grava(self):
        u = User.objects.create_user("ver", password="x")
        self.client.force_login(u)
        self.assertEqual(self.post("pagina_api_gravar", {"col": "cfap", "id": "config", "dados": {}}).status_code, 403)
        self.assertIn('"podeEscrever": false', self.client.get("/").content.decode())

    def test_trava(self):
        self.client.force_login(self.adm)
        self.assertTrue(self.post("pagina_api_trava", {"chave": "cfap/geracao"}).json()["acquired"])
        self.assertFalse(self.post("pagina_api_trava", {"chave": "cfap/geracao"}).json()["acquired"])

    def test_importar_e_publico(self):
        self.client.force_login(self.adm)
        copia = {"formato": "cfap-escalas-pagina", "config": {"turma": "CFP"}, "alunos": [[601, "SILVA", 1], [602, "SOUZA", 0]],
                 "impedimentos": [], "escalas": {"2026-12-07": {"data": "2026-12-07"}}, "brasoes": {}}
        r = self.post("pagina_api_importar", copia).json()
        self.assertEqual((r["alunos"], r["escalas"]), (2, 1))
        self.assertEqual(self.client.get(reverse("pagina_publico")).status_code, 404)
        html = '<script>x="https://cdnjs.cloudflare.com/ajax/libs/a.js"</script><script type="application/json" id="dados-publicos">{"versao":1}</script>'
        self.assertEqual(self.post("pagina_api_publicar", {"html": html}).status_code, 200)
        self.client.logout()
        pub = self.client.get(reverse("pagina_publico")).content.decode()
        self.assertIn("/static/pagina/libs/a.js", pub)


class ImportarServicoTest(TestCase):
    def test_importa_escala_monitores_oficiais(self):
        from django.contrib.auth import get_user_model
        from .models import DocPagina
        adm = get_user_model().objects.create_superuser("adm2", "a@b.c", "x")
        self.client.force_login(adm)
        copia = {"formato": "cfap-escalas-pagina", "alunos": [], "impedimentos": [], "escalas": {},
                 "servico": {"oficiais": {"2026-12-07": {"oficial": "CAP PM SILVA", "adjunto": "SUB TEN SOUZA"}}, "monitores": {}, "docs": {}},
                 "xerifes": {"dias": {"2026-12-06": {"21": 2103}}}}
        r = self.client.post(reverse("pagina_api_importar"), data=json.dumps(copia), content_type="application/json")
        self.assertEqual(r.status_code, 200)
        self.assertEqual(DocPagina.objects.get(col="cfap", ident="servico").dados["oficiais"]["2026-12-07"]["oficial"], "CAP PM SILVA")
        self.assertEqual(DocPagina.objects.get(col="cfap", ident="xerifes").dados["dias"]["2026-12-06"]["21"], 2103)


from django.test import override_settings as _ovr


@_ovr(CFAP_CHAVE_SISTEMA="chave-teste")
class SistemaCfapTest(TestCase):
    url = "/api/sistema-cfap/alteracoes/"

    def _post(self, corpo, chave="chave-teste"):
        return self.client.post(self.url, data=json.dumps(corpo), content_type="application/json",
                                HTTP_AUTHORIZATION=f"Bearer {chave}")

    def _lista(self):
        from .models import DocPagina
        return DocPagina.objects.get(col="cfap", ident="impedimentos").dados["lista"]

    def test_chave_errada_recusa(self):
        self.assertEqual(self._post({"alteracoes": []}, chave="errada").status_code, 401)

    def test_recebe_atualiza_e_cancela(self):
        from .models import DocPagina
        DocPagina.objects.create(col="cfap", ident="impedimentos", versao=1,
                                 dados={"lista": [{"id": "m1", "n": 2101, "tipo": "DM", "ini": "2026-12-01", "fim": "2026-12-02"}]})
        r = self._post({"alteracoes": [{"id": 7, "numero": "1018", "tipo": "dispensa médica", "inicio": "06/12/2026", "dias": 3,
                                        "registrado_por": "AL 1001"}]})
        self.assertEqual(r.json()["novas"], 1)
        l = self._lista()
        self.assertEqual(len(l), 2)
        self.assertEqual(l[1], {"id": "sis-7", "n": 1018, "tipo": "DM", "det": "", "ini": "2026-12-06", "fim": "2026-12-08",
                                "origem": "sistema", "por": "AL 1001"})
        r = self._post({"id": 7, "numero": 1018, "tipo": "Férias", "inicio": "2026-12-06", "fim": "2026-12-20"})
        self.assertEqual(r.json()["atualizadas"], 1)
        self.assertEqual(self._lista()[1]["tipo"], "F.CFAP")   # nome antigo vira o código do SICFAP
        r = self._post([{"id": 7, "cancelada": True}])
        self.assertEqual(r.json()["apagadas"], 1)
        self.assertEqual([i["id"] for i in self._lista()], ["m1"])   # a lançada à mão continua

    def test_lista_completa_apaga_as_que_sairam(self):
        self._post({"alteracoes": [{"id": 1, "numero": 1018, "tipo": "DM", "inicio": "2026-12-06"},
                                   {"id": 2, "numero": 1019, "tipo": "Licença", "inicio": "2026-12-06"}]})
        r = self._post({"completo": True, "alteracoes": [{"id": 2, "numero": 1019, "tipo": "Licença", "inicio": "2026-12-06"}]})
        self.assertEqual([i["id"] for i in self._lista()], ["sis-2"])
        self.assertEqual(r.json()["apagadas"], 1)

    def test_so_tipos_da_regra(self):
        from alunos.models import Aluno, Impedimento, Pelotao
        Aluno.objects.create(numero=1018, nome_guerra="SILVA", pelotao=Pelotao.objects.create(numero=10))
        r = self._post({"alteracoes": [{"id": 1, "numero": 1018, "tipo": "SV", "inicio": "2026-12-06"},
                                       {"id": 2, "numero": 1018, "tipo": "Serviço", "inicio": "2026-12-06"},
                                       {"id": 3, "numero": 1018, "tipo": "F", "inicio": "2026-12-06"},
                                       {"id": 4, "numero": 1018, "tipo": "LTSP", "inicio": "2026-12-07"},
                                       {"id": 5, "numero": 1018, "tipo": "Fora de forma", "inicio": "2026-12-08"}]})
        self.assertEqual(r.json()["novas"], 3)
        self.assertEqual([(i["id"], i["tipo"]) for i in self._lista()], [("sis-3", "F"), ("sis-4", "LTSP"), ("sis-5", "FF")])
        # na escala do /escala/ só entra a que tira o aluno (LTSP); falta e fora de forma são só registro
        self.assertEqual(list(Impedimento.objects.values_list("documento", "tipo")), [("sistema:sis-4", "licenca")])

    def test_dados_errados(self):
        self.assertEqual(self._post({"id": 1, "tipo": "DM", "inicio": "2026-12-06"}).status_code, 400)
        self.assertEqual(self.client.get(self.url, HTTP_AUTHORIZATION="Bearer chave-teste").json()["ok"], True)

    @_ovr(CFAP_CHAVE_SISTEMA="")
    def test_sem_chave_desligado(self):
        self.assertEqual(self._post({"alteracoes": []}).status_code, 503)


class SistemaTesteTest(TestCase):
    """Tela separada /sistema-cfap-teste/: o que for registrado vai sozinho para as alterações da escala."""

    def setUp(self):
        from django.contrib.auth.models import User
        from .models import DocPagina
        DocPagina.objects.create(col="cfap", ident="alunos", dados={"lista": [[1018, "SILVA", 1]]}, versao=1)
        self.client.force_login(User.objects.create_superuser("adm", password="x-segura-123"))

    def lista(self):
        from .models import DocPagina
        return DocPagina.objects.get(col="cfap", ident="impedimentos").dados["lista"]

    def enviar(self, texto, nome="alteracoes.txt"):
        from django.core.files.uploadedfile import SimpleUploadedFile
        return self.client.post("/sistema-cfap-teste/", {"acao": "ler", "data": "2026-12-07",
                                "arquivo": SimpleUploadedFile(nome, texto.encode())}, follow=True)

    def test_documento_confere_e_envia(self):
        url = "/sistema-cfap-teste/"
        self.assertContains(self.client.get(url), "Enviar documento com as alterações")
        r = self.enviar("ALTERAÇÕES DO 10º PEL\n1018 DM 3 dias\n9999 férias")
        self.assertContains(r, "Conferir")
        self.assertContains(r, "Aluno não cadastrado")
        r = self.client.post(url, {"acao": "registrar", "m0": "1"}, follow=True)
        self.assertContains(r, "Já estão na escala")
        i = self.lista()[0]
        self.assertEqual((i["n"], i["tipo"], i["ini"], i["fim"], i["origem"]), (1018, "DM", "2026-12-07", "2026-12-09", "sistema"))
        self.assertIn("alteracoes.txt", i["por"])
        self.client.post(url, {"acao": "apagar", "id": i["id"]})
        self.assertEqual(self.lista(), [])

    def test_corrige_antes_de_enviar_e_apaga_todas(self):
        self.enviar("1018 licença")
        self.client.post("/sistema-cfap-teste/", {"acao": "registrar", "m0": "1", "t0": "Férias", "i0": "2026-12-10",
                                                  "f0": "2026-12-20", "d0": "corrigido"})
        i = self.lista()[0]
        self.assertEqual((i["tipo"], i["ini"], i["fim"], i["det"]), ("F.CFAP", "2026-12-10", "2026-12-20", "corrigido"))
        self.client.post("/sistema-cfap-teste/", {"acao": "apagar-todas"})
        self.assertEqual(self.lista(), [])

    def test_chega_no_sistema_completo(self):
        """O que é enviado aparece também em /escala/ (impedimentos do sistema completo) e sai junto ao apagar."""
        from alunos.models import Aluno, Impedimento, Pelotao
        Aluno.objects.create(numero=1018, nome_guerra="SILVA", pelotao=Pelotao.objects.create(numero=10))
        self.enviar("1018 DM 3 dias\n1101 férias")
        r = self.client.post("/sistema-cfap-teste/", {"acao": "registrar", "m0": "1"}, follow=True)
        self.assertNotContains(r, "Não cadastrados")
        imp = Impedimento.objects.get()
        self.assertEqual((imp.aluno.numero, imp.tipo, str(imp.inicio), str(imp.fim)),
                         (1018, "dispensa_medica", "2026-12-07", "2026-12-09"))
        self.assertIn("Xerifes (teste)", imp.detalhe)
        self.client.post("/sistema-cfap-teste/", {"acao": "apagar-todas"})
        self.assertFalse(Impedimento.objects.exists())

    def test_aluno_so_da_pagina_e_cadastrado_no_sistema_completo(self):
        from alunos.models import Impedimento
        self.enviar("1018 DM")
        r = self.client.post("/sistema-cfap-teste/", {"acao": "registrar", "m0": "1"}, follow=True)
        self.assertNotContains(r, "Não cadastrados")
        imp = Impedimento.objects.get()
        self.assertEqual((imp.aluno.numero, imp.aluno.nome_guerra, imp.aluno.pelotao.numero), (1018, "SILVA", 10))

    def test_ano_por_extenso_nao_e_aluno(self):
        r = self.enviar("1018 DM\nBelém, 07 de dezembro de 2026.\nAno de 2026")
        self.assertContains(r, "AL 1018")
        self.assertNotContains(r, "AL 2026")

    def test_documento_sem_alteracoes(self):
        r = self.enviar("Nada aqui")
        self.assertContains(r, "Não encontrei alterações")

    def test_banco_dos_xerifes_avisa_o_site(self):
        """O banco dos Xerifes (Supabase) manda as alterações; só mexe nas de teste; completo acerta a lista."""
        import json
        from django.test import Client
        from .xerifes_api import chave
        r = self.client.get("/sistema-cfap-teste/")
        self.assertIn(chave(), r.context["sql_supabase"])
        self.assertIn("http://testserver/api/xerifes-teste/receber/", r.context["sql_supabase"])
        c, aut = Client(), {"HTTP_AUTHORIZATION": f"Bearer {chave()}", "HTTP_ORIGIN": "https://pel-app.github.io"}
        post = lambda d, **k: c.post("/api/xerifes-teste/receber/", json.dumps(d), content_type="application/json", **k)
        self.assertEqual(post({"alteracoes": []}, HTTP_AUTHORIZATION="Bearer errada").status_code, 401)
        from .sistema_cfap import aplicar, _converter
        aplicar([_converter({"id": "real-1", "numero": 1018, "tipo": "DM", "inicio": "2026-12-01", "fim": "2026-12-01"})])
        u = "6f1c2b9e-0000-4000-8000-000000000001"
        post({"alteracoes": [{"id": u, "numero": 1018, "tipo": "Férias", "inicio": "2026-12-07", "fim": "2026-12-20",
                              "detalhe": "", "registrado_por": "AL 1001 · doc.pdf"}]}, **aut)
        i = [x for x in self.lista() if x["id"] == "sis-teste-" + u][0]
        self.assertEqual((i["tipo"], i["fim"], i["por"]), ("F.CFAP", "2026-12-20", "Xerifes · AL 1001 · doc.pdf"))
        post({"alteracoes": [{"id": u, "cancelada": True}]}, **aut)
        self.assertEqual([x["id"] for x in self.lista()], ["sis-real-1"])
        post({"alteracoes": [{"id": u, "numero": 1018, "tipo": "DM", "inicio": "2026-12-07", "fim": "2026-12-07"}]}, **aut)
        post({"completo": True, "alteracoes": []}, **aut)   # lista vazia lá: some daqui, a real fica
        self.assertEqual([x["id"] for x in self.lista()], ["sis-real-1"])

    def test_some_quando_ligado(self):
        with self.settings(CFAP_SISTEMA_LIGADO=True):
            self.assertEqual(self.client.get("/sistema-cfap-teste/").status_code, 404)


class PonteEscalaTest(TestCase):
    """O que é subido na página (alunos, oficiais, adjuntos, monitores) chega ao sistema completo (/escala/)."""

    def setUp(self):
        from . import ponte_escala
        from .models import DocPagina
        ponte_escala._visto.clear()
        DocPagina.objects.create(col="cfap", ident="alunos", versao=1,
                                 dados={"lista": [[1018, "SILVA", 1], [1019, "COSTA", 0], [601, "LIMA", 1]]})
        DocPagina.objects.create(col="cfap", ident="servico", versao=2, dados={
            "listaOf": [{"nome": "CAP QOPM LOBATO"}, {"nome": "1º TEN QOPM BAIA"}],
            "listaAdj": [{"nome": "1º SGT PM REIS"}, {"nome": "2º SGT PM NUNES"}, {"nome": "3º SGT PM BRAGA"}],
            "lista": [{"nome": "2º SGT PM MONTEIRO", "grade": "A"}, {"nome": "CB PM CORRÊA", "grade": "B"},
                      {"nome": "SD PM GOMES", "grade": ""}],
            "rodizio": {"of": {"inicio": "2026-12-07"}, "adj": {"inicio": "2026-12-07"}},
            "oficiais": {"2026-12-10": {"oficial": "MAJ QOPM RAIOL"}}})

    def test_alunos_e_monitores(self):
        from alunos.models import Aluno, Pelotao
        from monitores.models import Monitor
        from .ponte_escala import sincronizar
        Aluno.objects.create(numero=999, nome_guerra="VELHO", pelotao=Pelotao.objects.create(numero=9))
        sincronizar()
        self.assertEqual(sorted(Aluno.objects.filter(ativo=True).values_list("numero", flat=True)), [601, 1018])
        self.assertFalse(Aluno.objects.get(numero=999).ativo)  # saiu da lista da página: inativo, não apagado
        self.assertEqual(Aluno.objects.get(numero=1018).pelotao.numero, 10)
        self.assertEqual(sorted(Monitor.objects.values_list("posto", "nome_guerra", "grade")),
                         [("2º Sgt PM", "MONTEIRO", "A"), ("Cb PM", "CORRÊA", "B")])

    def test_rodizio_oficial_e_adjunto(self):
        from datetime import date
        from .ponte_escala import oficial_adjunto
        self.assertEqual(oficial_adjunto(date(2026, 12, 7)), ("CAP QOPM LOBATO", "1º SGT PM REIS"))
        self.assertEqual(oficial_adjunto(date(2026, 12, 8)), ("1º TEN QOPM BAIA", "2º SGT PM NUNES"))
        self.assertEqual(oficial_adjunto(date(2026, 12, 9)), ("CAP QOPM LOBATO", "3º SGT PM BRAGA"))
        self.assertEqual(oficial_adjunto(date(2026, 12, 10))[0], "MAJ QOPM RAIOL")  # lançado à mão no dia

    def test_escala_gerada_vem_com_oficial(self):
        from datetime import date
        from django.core.management import call_command
        from escalas.regras import gerar_dia
        call_command("configurar_inicial", verbosity=0)
        e = gerar_dia(date(2026, 12, 7))
        self.assertEqual((e.oficial_dia, e.adjunto), ("CAP QOPM LOBATO", "1º SGT PM REIS"))
