from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.models import Configuracao, registrar
from core.permissoes import exige, exige_tela
from core.utils import contexto_data, data_da_tela, hoje, ler_data

from .models import Monitor, Presenca, grade_do_dia
from .models import frequencia as calcular_frequencia

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


@login_required
@exige_tela("monitores")
def tela(request):
    data = data_da_tela(request)
    ctx = contexto_data(data)
    g = ctx["grade"]
    outra = "B" if g == "A" else "A"

    ativos = list(Monitor.objects.filter(ativo=True))
    presencas_dia = {p.monitor_id: p.situacao for p in Presenca.objects.filter(data=data)}
    de_servico = [m for m in ativos if m.grade == g]
    for m in de_servico:
        m.situacao = presencas_dia.get(m.pk, "")

    # frequência do mês (até hoje)
    inicio_mes = data.replace(day=1)
    fim_mes = (inicio_mes + timedelta(days=32)).replace(day=1) - timedelta(days=1)
    frequencia = calcular_frequencia(inicio_mes, min(fim_mes, hoje()))

    ctx.update({
        "de_servico": de_servico,
        "de_folga": [m for m in ativos if m.grade == outra],
        "outra_grade": outra,
        "situacoes": Presenca.SITUACOES,
        "frequencia": frequencia,
        "nome_mes": f"{MESES[data.month - 1]} de {data.year}",
        "config": Configuracao.atual(),
        "aba": "monitores",
    })
    return render(request, "monitores/tela.html", ctx)


@login_required
@require_POST
@exige("presenca")
def marcar_presenca(request, monitor_id):
    monitor = get_object_or_404(Monitor, pk=monitor_id)
    data = data_da_tela(request)
    situacao = request.POST.get("situacao")
    validas = dict(Presenca.SITUACOES)
    if situacao not in validas:
        messages.error(request, "Situação inválida.")
    else:
        atual = Presenca.objects.filter(monitor=monitor, data=data).first()
        if atual and atual.situacao == situacao:
            # clicar de novo na mesma situação desfaz o registro
            atual.delete()
            registrar(request.user, f"Presença {data:%d/%m}: registro de {monitor} desfeito", "presenca")
        else:
            Presenca.objects.update_or_create(
                monitor=monitor, data=data,
                defaults={"situacao": situacao, "registrado_por": request.user},
            )
            registrar(request.user, f"Presença {data:%d/%m}: {monitor} · {validas[situacao]}", "presenca")
    destino = "painel" if request.POST.get("voltar_para") == "painel" else "monitores"
    return redirect(f"{reverse(destino)}?data={data.isoformat()}")


@login_required
@require_POST
@exige("configurar")
def ajustar_alternancia(request):
    nova = ler_data(request.POST.get("data_referencia"), padrao=None)
    cfg = Configuracao.atual()
    if isinstance(nova, date):
        cfg.data_referencia_grade_a = nova
        cfg.save()
        registrar(request.user, f"Alternância ajustada: Grade A de serviço em {nova:%d/%m/%Y}")
        messages.success(request, f"Alternância ajustada: a Grade A está de serviço em {nova:%d/%m/%Y}.")
    return redirect(f"{reverse('monitores')}?data={data_da_tela(request).isoformat()}")
