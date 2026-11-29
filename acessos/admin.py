from django.contrib import admin, messages

from .models import Delegacao
from .servicos import criar_acesso


@admin.register(Delegacao)
class DelegacaoAdmin(admin.ModelAdmin):
    """Somente consulta. Delegar e revogar é feito na tela Acessos."""
    list_display = ["usuario", "funcao", "delegante", "inicio", "fim", "revogada_em"]
    list_filter = ["delegante"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


def acao_criar_acessos(modeladmin, request, queryset):
    """Ação de Cadastros: cria usuário e senha provisória para os selecionados."""
    criados, ja_tinham = [], 0
    for pessoa in queryset:
        r = criar_acesso(pessoa, request.user)
        if r:
            criados.append(f"{pessoa}: usuário {r[0]} · senha provisória {r[1]}")
        else:
            ja_tinham += 1
    if criados:
        messages.success(
            request,
            "Acessos criados. Anote e entregue pessoalmente; a senha será trocada no primeiro acesso. — "
            + " | ".join(criados),
        )
    if ja_tinham:
        messages.info(request, f"{ja_tinham} já tinha(m) acesso e não foi(ram) alterado(s).")


acao_criar_acessos.short_description = "Criar acesso ao sistema (usuário e senha provisória)"
