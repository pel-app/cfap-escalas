"""Testes de acesso e delegação."""

from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from alunos.models import Aluno
from core.models import RegistroAlteracao
from materiais.models import Cautela, Item

from .models import Acesso, Delegacao
from .servicos import criar_acesso


class DelegacaoTest(TestCase):
    def setUp(self):
        call_command("carregar_exemplo", stdout=open("/dev/null", "w"))
        self.aluno = User.objects.get(username="aluno")    # Aluno de Dia, com delegação de material e impedimento
        self.aluno2 = User.objects.get(username="aluno2")  # sem delegação
        self.monitor = User.objects.get(username="monitor")

    def entrar(self, u):
        self.client.force_login(u)

    def item_livre(self):
        return Item.objects.exclude(pk__in=Cautela.objects.filter(devolucao__isnull=True).values("item")).first()

    def test_aluno_sem_delegacao_so_ve_a_propria_ficha(self):
        self.entrar(self.aluno2)
        self.assertRedirects(self.client.get(reverse("painel")), reverse("minha_ficha"))
        self.assertRedirects(self.client.get(reverse("material")), reverse("minha_ficha"))
        self.assertEqual(self.client.get(reverse("minha_ficha")).status_code, 200)
        outro = Aluno.objects.exclude(pk=self.aluno2.acesso.aluno_id).first()
        self.assertRedirects(self.client.get(reverse("aluno_ficha", args=[outro.pk])), reverse("minha_ficha"))

    def test_aluno_sem_delegacao_nao_registra_material(self):
        self.entrar(self.aluno2)
        item = self.item_livre()
        self.client.post(reverse("material_cautelar"), {"aluno": self.aluno2.acesso.aluno_id, "itens": [item.pk]})
        self.assertFalse(Cautela.objects.filter(item=item, devolucao__isnull=True).exists())

    def test_aluno_delegado_registra_e_fica_anotado(self):
        self.entrar(self.aluno)
        self.assertEqual(self.client.get(reverse("material")).status_code, 200)
        item = self.item_livre()
        self.client.post(reverse("material_cautelar"), {"aluno": self.aluno2.acesso.aluno_id, "itens": [item.pk]})
        self.assertTrue(Cautela.objects.filter(item=item, devolucao__isnull=True).exists())
        r = RegistroAlteracao.objects.filter(categoria="material").first()
        self.assertEqual(r.usuario, self.aluno)
        self.assertIn("por delegação de", r.texto)

    def test_aluno_delegado_nao_faz_o_que_nao_foi_delegado(self):
        self.entrar(self.aluno)
        self.assertRedirects(self.client.get(reverse("escala")), reverse("minha_ficha"))
        self.client.post(reverse("escala_gerar"), {"data": "2030-01-01"})
        from escalas.models import Servico
        self.assertFalse(Servico.objects.filter(data="2030-01-01").exists())

    def test_delegacao_vencida_ou_revogada_perde_acesso(self):
        d = Delegacao.objects.get(usuario=self.aluno)
        d.fim = timezone.now() - timedelta(minutes=1)
        d.save()
        self.entrar(self.aluno)
        self.assertRedirects(self.client.get(reverse("material")), reverse("minha_ficha"))

    def test_monitor_delega_e_revoga(self):
        self.entrar(self.monitor)
        fim = timezone.localtime(timezone.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("delegar"), {"usuario": self.aluno2.pk, "acoes": ["material"], "funcao": "Auxiliar", "fim": fim})
        d = Delegacao.objects.get(usuario=self.aluno2)
        self.assertEqual(d.acoes, ["material"])
        self.client.post(reverse("revogar", args=[d.pk]))
        d.refresh_from_db()
        self.assertIsNotNone(d.revogada_em)

    def test_nao_delega_acao_proibida_nem_alem_do_limite(self):
        self.entrar(self.monitor)
        fim = timezone.localtime(timezone.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("delegar"), {"usuario": self.aluno2.pk, "acoes": ["escala_gerar", "presenca"], "funcao": "x", "fim": fim})
        self.assertFalse(Delegacao.objects.filter(usuario=self.aluno2).exists())
        longe = timezone.localtime(timezone.now() + timedelta(days=10)).strftime("%Y-%m-%dT%H:%M")
        self.client.post(reverse("delegar"), {"usuario": self.aluno2.pk, "acoes": ["material"], "funcao": "x", "fim": longe})
        self.assertFalse(Delegacao.objects.filter(usuario=self.aluno2).exists())

    def test_reserva_e_comando_nao_delegam(self):
        fim = timezone.localtime(timezone.now() + timedelta(hours=4)).strftime("%Y-%m-%dT%H:%M")
        for login in ["reserva", "capitao"]:
            self.entrar(User.objects.get(username=login))
            self.client.post(reverse("delegar"), {"usuario": self.aluno2.pk, "acoes": ["material"], "funcao": "x", "fim": fim})
        self.assertFalse(Delegacao.objects.filter(usuario=self.aluno2).exists())

    def test_comando_ve_tela_de_acessos(self):
        self.entrar(User.objects.get(username="capitao"))
        r = self.client.get(reverse("acessos"))
        self.assertContains(r, "Delegações ativas")
        self.assertNotContains(r, "Delegar tarefa a um aluno")


class SenhaProvisoriaTest(TestCase):
    def setUp(self):
        call_command("configurar_inicial", stdout=open("/dev/null", "w"))

    def test_criar_acesso_obriga_trocar_senha(self):
        a = Aluno.objects.create(numero=999, nome_guerra="Novo")
        login, senha = criar_acesso(a)
        self.assertEqual(login, "al999")
        self.assertTrue(self.client.login(username=login, password=senha))
        self.assertRedirects(self.client.get(reverse("painel")), reverse("trocar_senha"))
        self.client.post(reverse("trocar_senha"), {
            "old_password": senha, "new_password1": "Cfap#Segura2026", "new_password2": "Cfap#Segura2026",
        })
        self.assertFalse(Acesso.objects.get(aluno=a).deve_trocar_senha)
        self.assertRedirects(self.client.get(reverse("painel")), reverse("minha_ficha"))
