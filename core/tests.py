"""Testa se todas as telas abrem e as ações principais funcionam."""

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from materiais.models import Cautela, Item
from monitores.models import Monitor, Presenca


class TelasTest(TestCase):
    def setUp(self):
        call_command("carregar_exemplo", stdout=open("/dev/null", "w"))
        self.user = User.objects.create_user("teste", password="senha-teste-123", is_staff=True)
        self.client.force_login(self.user)

    def test_login_obrigatorio(self):
        self.client.logout()
        r = self.client.get(reverse("painel"))
        self.assertEqual(r.status_code, 302)

    def test_todas_as_telas_abrem(self):
        for nome in ["painel", "escala", "monitores", "alunos", "material", "registro"]:
            r = self.client.get(reverse(nome))
            self.assertEqual(r.status_code, 200, nome)

    def test_marcar_presenca(self):
        m = Monitor.objects.first()
        self.client.post(reverse("monitor_presenca", args=[m.pk]), {"situacao": "falta", "data": "2026-05-01"})
        self.assertEqual(Presenca.objects.get(monitor=m, data="2026-05-01").situacao, "falta")

    def test_cautelar_e_devolver(self):
        livre = Item.objects.exclude(cautelas__devolucao__isnull=True).first()
        aluno_id = Cautela.objects.first().aluno_id
        self.client.post(reverse("material_cautelar"), {"aluno": aluno_id, "itens": [livre.pk]})
        c = Cautela.objects.get(item=livre, devolucao__isnull=True)
        self.client.post(reverse("material_devolver", args=[c.pk]))
        c.refresh_from_db()
        self.assertIsNotNone(c.devolucao)
