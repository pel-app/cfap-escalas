from django.contrib import admin

from .models import Configuracao, RegistroAlteracao


@admin.register(Configuracao)
class ConfiguracaoAdmin(admin.ModelAdmin):
    def has_add_permission(self, request):
        return not Configuracao.objects.exists()

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(RegistroAlteracao)
class RegistroAlteracaoAdmin(admin.ModelAdmin):
    """Somente leitura: o registro de alterações não pode ser editado."""
    list_display = ["momento", "usuario", "texto"]
    list_filter = ["usuario"]
    search_fields = ["texto"]
    date_hierarchy = "momento"

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
