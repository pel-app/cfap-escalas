"""Cria os perfis de acesso (Comando, Administrador, Monitor, Reserva de material).
Pode ser executado várias vezes.

    python manage.py criar_perfis
"""

from django.contrib.auth.models import Group, Permission
from django.core.management.base import BaseCommand

from core.permissoes import ADMINISTRADOR, PERFIS

# Apps cujos cadastros o Administrador pode gerenciar em "Cadastros"
APPS_CADASTRO = ["alunos", "monitores", "escalas", "materiais", "acessos"]


class Command(BaseCommand):
    help = "Cria os perfis de acesso e dá ao Administrador acesso aos cadastros."

    def handle(self, *args, **opts):
        for nome in PERFIS:
            Group.objects.get_or_create(name=nome)

        admin = Group.objects.get(name=ADMINISTRADOR)
        perms = Permission.objects.filter(content_type__app_label__in=APPS_CADASTRO)
        perms = perms | Permission.objects.filter(
            content_type__app_label="core", codename__in=["view_configuracao", "change_configuracao", "view_registroalteracao"]
        )
        perms = perms | Permission.objects.filter(
            content_type__app_label="auth", codename__in=["add_user", "change_user", "view_user", "view_group"]
        )
        admin.permissions.set(perms)
        self.stdout.write(self.style.SUCCESS("Perfis prontos: " + ", ".join(PERFIS)))
