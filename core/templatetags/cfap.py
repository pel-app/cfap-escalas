from django import template

register = template.Library()

CLASSES_SITUACAO = {"presente": "ok", "atraso": "warn", "falta": "crit", "dispensado": "info"}


@register.filter
def classe_situacao(situacao):
    """Cor do botão/etiqueta de presença."""
    return CLASSES_SITUACAO.get(situacao, "mute")
