from django.contrib import admin

from acessos.admin import acao_criar_acessos
from core.admin_base import AdminRegistrado

from .models import Monitor, Permuta, Presenca


@admin.register(Monitor)
class MonitorAdmin(AdminRegistrado):
    list_display = ["nome_guerra", "posto", "grade", "matricula", "ativo"]
    list_filter = ["grade", "posto", "ativo"]
    list_editable = ["grade", "ativo"]
    search_fields = ["nome_guerra", "matricula"]
    actions = [acao_criar_acessos]


@admin.register(Presenca)
class PresencaAdmin(AdminRegistrado):
    list_display = ["data", "monitor", "situacao", "registrado_por", "registrado_em"]
    list_filter = ["situacao", "monitor__grade"]
    date_hierarchy = "data"
    readonly_fields = ["registrado_por", "registrado_em"]


@admin.register(Permuta)
class PermutaAdmin(AdminRegistrado):
    list_display = ["data", "sai", "entra", "motivo", "registrado_por"]
    date_hierarchy = "data"
    readonly_fields = ["registrado_por"]
