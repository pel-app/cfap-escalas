from django.contrib import admin, messages
from django.contrib.auth.admin import UserAdmin
from django.contrib.auth.models import Group, User

from acessos.models import Acesso
from acessos.servicos import nova_senha_provisoria

from .admin_base import AdminRegistrado
from .models import Configuracao, RegistroAlteracao, registrar


@admin.register(Configuracao)
class ConfiguracaoAdmin(AdminRegistrado):
    def has_add_permission(self, request):
        return not Configuracao.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RegistroAlteracao)
class RegistroAlteracaoAdmin(admin.ModelAdmin):
    """Somente leitura: o registro de alterações não pode ser editado."""
    list_display = ["momento", "categoria", "usuario", "texto"]
    list_filter = ["categoria", "usuario"]
    search_fields = ["texto"]
    date_hierarchy = "momento"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


# --- Usuários ---------------------------------------------------------------
# O administrador do sistema (ex.: o cabo) cria usuários e escolhe o perfil,
# mas não pode dar a si mesmo nem a outros poderes de superusuário.
admin.site.unregister(User)


class AcessoInline(admin.StackedInline):
    model = Acesso
    can_delete = False
    extra = 0
    max_num = 1
    verbose_name = "vínculo com o cadastro"
    autocomplete_fields = []
    fields = ["monitor", "aluno", "deve_trocar_senha"]


@admin.action(description="Gerar senha provisória (troca obrigatória no próximo acesso)")
def acao_nova_senha(modeladmin, request, queryset):
    linhas = []
    for u in queryset:
        if u.is_superuser and not request.user.is_superuser:
            continue
        linhas.append(f"{u.username}: {nova_senha_provisoria(u, request.user)}")
    if linhas:
        messages.success(request, "Senhas provisórias — entregue pessoalmente: " + " | ".join(linhas))


@admin.register(User)
class UsuarioAdmin(UserAdmin):
    list_display = ["username", "first_name", "perfis", "is_active", "last_login"]
    list_filter = ["groups", "is_active"]
    inlines = [AcessoInline]
    actions = [acao_nova_senha]

    @admin.display(description="perfil")
    def perfis(self, obj):
        return ", ".join(g.name for g in obj.groups.all()) or "—"

    def get_fieldsets(self, request, obj=None):
        if request.user.is_superuser:
            return super().get_fieldsets(request, obj)
        if obj is None:
            return self.add_fieldsets
        return (
            (None, {"fields": ("username", "password")}),
            ("Dados pessoais", {"fields": ("first_name", "last_name", "email")}),
            ("Acesso", {"fields": ("is_active", "is_staff", "groups"),
                        "description": "Escolha o perfil em “Grupos”. "
                                       "Marque “Membro da equipe” apenas para quem vai usar Cadastros."}),
        )

    def has_change_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_change_permission(request, obj)

    def has_delete_permission(self, request, obj=None):
        if obj is not None and obj.is_superuser and not request.user.is_superuser:
            return False
        return super().has_delete_permission(request, obj)

    def save_model(self, request, obj, form, change):
        if not request.user.is_superuser:
            obj.is_superuser = False
        super().save_model(request, obj, form, change)
        acao = "alterado" if change else "criado"
        registrar(request.user, f"Cadastro: usuário “{obj.username}” {acao}", "cadastro")

    def save_related(self, request, form, formsets, change):
        super().save_related(request, form, formsets, change)
        perfis = ", ".join(g.name for g in form.instance.groups.all()) or "sem perfil"
        registrar(request.user, f"Cadastro: perfil de “{form.instance.username}”: {perfis}", "cadastro")


admin.site.unregister(Group)
