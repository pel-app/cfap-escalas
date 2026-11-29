from django.contrib import admin

from .models import registrar


class AdminRegistrado(admin.ModelAdmin):
    """Base para as telas de Cadastros: toda inclusão, alteração ou exclusão
    feita ali também vai para o Registro de alterações."""

    def save_model(self, request, obj, form, change):
        super().save_model(request, obj, form, change)
        nome = obj._meta.verbose_name
        if change:
            campos = ", ".join(form.changed_data) if form and form.changed_data else "sem mudanças"
            registrar(request.user, f"Cadastro: {nome} “{obj}” alterado ({campos})", "cadastro")
        else:
            registrar(request.user, f"Cadastro: {nome} “{obj}” incluído", "cadastro")

    def delete_model(self, request, obj):
        texto = f"Cadastro: {obj._meta.verbose_name} “{obj}” excluído"
        super().delete_model(request, obj)
        registrar(request.user, texto, "cadastro")

    def delete_queryset(self, request, queryset):
        nomes = [str(o) for o in queryset]
        nome = queryset.model._meta.verbose_name_plural
        super().delete_queryset(request, queryset)
        registrar(request.user, f"Cadastro: {nome} excluídos: {', '.join(nomes)}"[:500], "cadastro")
