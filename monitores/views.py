from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.models import Configuracao, registrar
from core.utils import contexto_data, data_da_tela, hoje, ler_data

from .models import Monitor, Presenca, grade_do_dia

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


@login_required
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
    ate = min(fim_mes, hoje())
    dias_por_grade = {"A": 0, "B": 0}
    d = inicio_mes
    while d <= ate:
        dias_por_grade[grade_do_dia(d)] += 1
        d += timedelta(days=1)
    contagens = {}
    for p in Presenca.objects.filter(data__range=(inicio_mes, ate)):
        contagens.setdefault(p.monitor_id, {}).setdefault(p.situacao, 0)
        contagens[p.monitor_id][p.situacao] += 1
    frequencia = []
    for m in ativos:
        c = contagens.get(m.pk, {})
        servicos = dias_por_grade[m.grade]
        registrados = sum(c.values())
        frequencia.append({
            "monitor": m, "servicos": servicos,
            "presente": c.get("presente", 0), "atraso": c.get("atraso", 0),
            "falta": c.get("falta", 0), "dispensado": c.get("dispensado", 0),
            "sem_registro": max(0, servicos - registrados),
        })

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
            registrar(request.user, f"Presença {data:%d/%m}: registro de {monitor} desfeito")
        else:
            Presenca.objects.update_or_create(
                monitor=monitor, data=data,
                defaults={"situacao": situacao, "registrado_por": request.user},
            )
            registrar(request.user, f"Presença {data:%d/%m}: {monitor} · {validas[situacao]}")
    destino = "painel" if request.POST.get("voltar_para") == "painel" else "monitores"
    return redirect(f"{reverse(destino)}?data={data.isoformat()}")


@login_required
@require_POST
def ajustar_alternancia(request):
    nova = ler_data(request.POST.get("data_referencia"), padrao=None)
    cfg = Configuracao.atual()
    if isinstance(nova, date):
        cfg.data_referencia_grade_a = nova
        cfg.save()
        registrar(request.user, f"Alternância ajustada: Grade A de serviço em {nova:%d/%m/%Y}")
        messages.success(request, f"Alternância ajustada: a Grade A está de serviço em {nova:%d/%m/%Y}.")
    return redirect(f"{reverse('monitores')}?data={data_da_tela(request).isoformat()}")
