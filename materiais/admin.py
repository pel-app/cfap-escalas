from django.contrib import admin

from .models import Cautela, Item, TipoMaterial


@admin.register(TipoMaterial)
class TipoMaterialAdmin(admin.ModelAdmin):
    list_display = ["nome"]


@admin.register(Item)
class ItemAdmin(admin.ModelAdmin):
    list_display = ["numero", "tipo", "em_uso", "observacao"]
    list_filter = ["tipo", "em_uso"]
    search_fields = ["numero"]


@admin.register(Cautela)
class CautelaAdmin(admin.ModelAdmin):
    list_display = ["item", "aluno", "retirada", "entregue_por", "devolucao", "recebido_por"]
    list_filter = ["item__tipo"]
    search_fields = ["aluno__nome_guerra", "aluno__numero", "item__numero"]
    date_hierarchy = "retirada"
    readonly_fields = ["registrado_por"]
