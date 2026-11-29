from datetime import date, timedelta

from django.utils import timezone

DIAS_SEMANA = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def hoje():
    return timezone.localdate()


def ler_data(valor, padrao=None):
    """Converte 'AAAA-MM-DD' em date. Valor inválido devolve o padrão (hoje)."""
    try:
        return date.fromisoformat(valor)
    except (TypeError, ValueError):
        return padrao or hoje()


def data_da_tela(request):
    """Data escolhida na tela (?data=AAAA-MM-DD), ou hoje."""
    return ler_data(request.GET.get("data") or request.POST.get("data"))


def contexto_data(data):
    """Variáveis usadas pelo seletor de data no topo das telas."""
    from monitores.models import grade_do_dia

    return {
        "data": data,
        "data_iso": data.isoformat(),
        "dia_semana": DIAS_SEMANA[data.weekday()],
        "anterior": (data - timedelta(days=1)).isoformat(),
        "proxima": (data + timedelta(days=1)).isoformat(),
        "e_hoje": data == hoje(),
        "hoje_iso": hoje().isoformat(),
        "grade": grade_do_dia(data),
    }
