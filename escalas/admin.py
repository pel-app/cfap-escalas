from django.contrib import admin

from core.admin_base import AdminRegistrado

from .models import (EscalaDia, Feriado, Funcao, ItemModelo, LocalManutencao, Manutencao,
                     ModeloEscala, Servico, TextoAtribuicao)


@admin.register(Funcao)
class FuncaoAdmin(AdminRegistrado):
    list_display = ["nome", "secao", "por_companhia", "vagas", "tem_sobreaviso", "mesmo_pelotao", "horario", "ordem", "ativa"]
    list_editable = ["vagas", "tem_sobreaviso", "mesmo_pelotao", "horario", "ordem", "ativa"]


class ItemModeloInline(admin.TabularInline):
    model = ItemModelo
    extra = 0


@admin.register(ModeloEscala)
class ModeloEscalaAdmin(AdminRegistrado):
    list_display = ["nome", "dias_semana", "usar_em_feriados", "incluir_manutencao"]
    inlines = [ItemModeloInline]
    filter_horizontal = ["textos"]


@admin.register(TextoAtribuicao)
class TextoAtribuicaoAdmin(AdminRegistrado):
    list_display = ["titulo", "destaque", "ordem"]
    list_editable = ["ordem"]


@admin.register(Feriado)
class FeriadoAdmin(AdminRegistrado):
    list_display = ["data", "nome"]


@admin.register(LocalManutencao)
class LocalManutencaoAdmin(AdminRegistrado):
    list_display = ["nome", "pelotoes_por_dia", "ordem", "ativo"]
    list_editable = ["pelotoes_por_dia", "ordem", "ativo"]


@admin.register(EscalaDia)
class EscalaDiaAdmin(admin.ModelAdmin):
    list_display = ["data", "modelo", "oficial_dia", "adjunto", "situacao", "publicada_por"]
    list_filter = ["situacao", "modelo"]
    date_hierarchy = "data"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Servico)
class ServicoAdmin(admin.ModelAdmin):
    list_display = ["data", "funcao", "companhia", "vaga", "tipo", "aluno"]
    list_filter = ["funcao", "tipo", "companhia"]
    date_hierarchy = "data"
    search_fields = ["aluno__nome_guerra", "aluno__numero"]

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


@admin.register(Manutencao)
class ManutencaoAdmin(admin.ModelAdmin):
    list_display = ["data", "local", "pelotao"]
    date_hierarchy = "data"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False


from .models import SecaoGuardada  # noqa: E402


@admin.register(SecaoGuardada)
class SecaoGuardadaAdmin(admin.ModelAdmin):
    list_display = ["nome", "atualizada_em"]
    search_fields = ["nome"]
