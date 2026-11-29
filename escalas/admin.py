from django.contrib import admin

from .models import Funcao, Servico


@admin.register(Funcao)
class FuncaoAdmin(admin.ModelAdmin):
    list_display = ["nome", "vagas", "ordem", "sobreaviso", "ativa"]
    list_editable = ["vagas", "ordem", "sobreaviso", "ativa"]


@admin.register(Servico)
class ServicoAdmin(admin.ModelAdmin):
    list_display = ["data", "funcao", "vaga", "aluno"]
    list_filter = ["funcao"]
    date_hierarchy = "data"
    search_fields = ["aluno__nome_guerra", "aluno__numero"]
