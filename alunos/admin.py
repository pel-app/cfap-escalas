from django.contrib import admin

from core.admin_base import AdminRegistrado
from acessos.admin import acao_criar_acessos
from core.models import registrar

from .models import Aluno, Companhia, Impedimento, Pelotao


class ImpedimentoInline(admin.TabularInline):
    model = Impedimento
    extra = 0
    fields = ["tipo", "inicio", "fim", "documento"]


@admin.register(Aluno)
class AlunoAdmin(AdminRegistrado):
    list_display = ["numero", "nome_guerra", "nome_completo", "pelotao", "ativo"]
    list_filter = ["pelotao__companhia", "pelotao", "ativo"]
    list_select_related = ["pelotao"]
    search_fields = ["numero", "nome_guerra", "nome_completo"]
    inlines = [ImpedimentoInline]
    actions = [acao_criar_acessos]

    def save_formset(self, request, form, formset, change):
        super().save_formset(request, form, formset, change)
        for obj in formset.new_objects:
            registrar(request.user, f"Impedimento (cadastros): {obj}", "impedimento")
        for obj, _ in formset.changed_objects:
            registrar(request.user, f"Impedimento alterado (cadastros): {obj}", "impedimento")
        for obj in formset.deleted_objects:
            registrar(request.user, f"Impedimento excluído (cadastros): {obj}", "impedimento")


@admin.register(Impedimento)
class ImpedimentoAdmin(AdminRegistrado):
    list_display = ["aluno", "tipo", "inicio", "fim", "documento", "criado_por"]
    list_filter = ["tipo"]
    search_fields = ["aluno__nome_guerra", "aluno__numero", "documento"]
    date_hierarchy = "inicio"
    readonly_fields = ["criado_por", "criado_em"]

    def save_model(self, request, obj, form, change):
        if not obj.criado_por_id:
            obj.criado_por = request.user
        super().save_model(request, obj, form, change)


class PelotaoInline(admin.TabularInline):
    model = Pelotao
    extra = 0
    fields = ["numero", "turma", "ativo"]


@admin.register(Companhia)
class CompanhiaAdmin(AdminRegistrado):
    list_display = ["nome", "faixa_pelotoes", "ordem"]
    inlines = [PelotaoInline]


@admin.register(Pelotao)
class PelotaoAdmin(AdminRegistrado):
    list_display = ["numero", "companhia", "turma", "ativo"]
    list_editable = ["companhia", "turma", "ativo"]
    list_filter = ["companhia", "turma"]
