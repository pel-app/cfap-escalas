from django.contrib import admin

from .models import Aluno, Impedimento


class ImpedimentoInline(admin.TabularInline):
    model = Impedimento
    extra = 0
    fields = ["tipo", "inicio", "fim", "documento"]


@admin.register(Aluno)
class AlunoAdmin(admin.ModelAdmin):
    list_display = ["numero", "nome_guerra", "nome_completo", "pelotao", "ativo"]
    list_filter = ["pelotao", "ativo"]
    search_fields = ["numero", "nome_guerra", "nome_completo"]
    inlines = [ImpedimentoInline]


@admin.register(Impedimento)
class ImpedimentoAdmin(admin.ModelAdmin):
    list_display = ["aluno", "tipo", "inicio", "fim", "documento", "criado_por"]
    list_filter = ["tipo"]
    search_fields = ["aluno__nome_guerra", "aluno__numero", "documento"]
    date_hierarchy = "inicio"
    readonly_fields = ["criado_por", "criado_em"]

    def save_model(self, request, obj, form, change):
        if not obj.criado_por_id:
            obj.criado_por = request.user
        super().save_model(request, obj, form, change)
