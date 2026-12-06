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
