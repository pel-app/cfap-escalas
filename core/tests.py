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
        for nome in ["painel", "escala", "monitores", "alunos", "material", "registro", "relatorio"]:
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

    def test_ficha_do_aluno(self):
        from alunos.models import Aluno

        a = Aluno.objects.get(nome_guerra="Ronaldo")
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
        self.client.post(reverse("escala_apagar"), {"data": "2026-01-01"})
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
        livre = Item.objects.exclude(cautelas__devolucao__isnull=True).first()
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
