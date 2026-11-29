from django.contrib import admin

from core.admin_base import AdminRegistrado

from .models import Cautela, Item, TipoMaterial


@admin.register(TipoMaterial)
class TipoMaterialAdmin(AdminRegistrado):
    list_display = ["nome"]


@admin.register(Item)
class ItemAdmin(AdminRegistrado):
    list_display = ["numero", "tipo", "em_uso", "observacao"]
    list_filter = ["tipo", "em_uso"]
    search_fields = ["numero"]


@admin.register(Cautela)
class CautelaAdmin(AdminRegistrado):
    list_display = ["item", "aluno", "retirada", "entregue_por", "devolucao", "recebido_por"]
    list_filter = ["item__tipo"]
    search_fields = ["aluno__nome_guerra", "aluno__numero", "item__numero"]
    date_hierarchy = "retirada"
    readonly_fields = ["registrado_por"]
