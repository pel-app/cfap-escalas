import calendar
from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.models import Configuracao, registrar
from core.permissoes import exige, exige_tela
from core.utils import DIAS_SEMANA, contexto_data, data_da_tela, hoje, ler_data

from .models import (Monitor, Permuta, Presenca, e_dia_de_expediente, grade_do_dia,
                     monitores_de_servico)
from .models import frequencia as calcular_frequencia

MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho",
         "agosto", "setembro", "outubro", "novembro", "dezembro"]


def voltar(data):
    return redirect(f"{reverse('monitores')}?data={data.isoformat()}")


def calendario_do_mes(ref):
    """Semanas do mês com a grade de serviço de cada dia, monitores e permutas."""
    cfg = Configuracao.atual()
    ativos = list(Monitor.objects.filter(ativo=True))
    por_grade = {}
    for m in ativos:
        por_grade.setdefault(m.grade, []).append(m)
    inicio = ref.replace(day=1)
    fim = ref.replace(day=calendar.monthrange(ref.year, ref.month)[1])
    permutas = {}
    for p in Permuta.objects.filter(data__range=(inicio, fim)).select_related("sai", "entra"):
        permutas.setdefault(p.data, []).append(p)
    semanas = []
    for semana in calendar.Calendar(firstweekday=0).monthdatescalendar(ref.year, ref.month):
        linha = []
        for d in semana:
            g = grade_do_dia(d, cfg)
            linha.append({
                "data": d, "iso": d.isoformat(), "do_mes": d.month == ref.month, "grade": g,
                "expediente": e_dia_de_expediente(d) and bool(por_grade.get("E")),
                "monitores": por_grade.get(g, []), "permutas": permutas.get(d, []), "hoje": d == hoje(),
            })
        semanas.append(linha)
    return semanas


@login_required
@exige_tela("monitores")
def tela(request):
    data = data_da_tela(request)
    ctx = contexto_data(data)
    cfg = Configuracao.atual()

    de_servico = monitores_de_servico(data)
    presencas = {p.monitor_id: p.situacao for p in Presenca.objects.filter(data=data)}
    for m in de_servico:
        m.situacao = presencas.get(m.pk, "")
    ids = {m.pk for m in de_servico}
    ativos = list(Monitor.objects.filter(ativo=True))

    inicio_mes = data.replace(day=1)
    fim_mes = inicio_mes.replace(day=calendar.monthrange(data.year, data.month)[1])
    letras = "ABCD"[: cfg.estilo_grade]
    grades = [{"letra": l, "monitores": [m for m in ativos if m.grade == l]} for l in letras]
    grades.append({"letra": "E", "monitores": [m for m in ativos if m.grade == "E"]})
    fora_do_estilo = [m for m in ativos if m.grade not in letras + "E"]

    ctx.update({
        "de_servico": de_servico,
        "situacoes": Presenca.SITUACOES,
        "folga": [m for m in ativos if m.pk not in ids],
        "permutas_dia": Permuta.objects.filter(data=data).select_related("sai", "entra", "registrado_por"),
        "grades": grades,
        "fora_do_estilo": fora_do_estilo,
        "semanas": calendario_do_mes(data),
        "dias_semana": DIAS_SEMANA,
        "frequencia": calcular_frequencia(inicio_mes, min(fim_mes, hoje())),
        "nome_mes": f"{MESES[data.month - 1]} de {data.year}",
        "config": cfg,
        "estilos": Configuracao.ESTILOS_GRADE,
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
            atual.delete()
            registrar(request.user, f"Presença {data:%d/%m}: registro de {monitor} desfeito", "presenca")
        else:
            Presenca.objects.update_or_create(monitor=monitor, data=data, defaults={"situacao": situacao, "registrado_por": request.user})
            registrar(request.user, f"Presença {data:%d/%m}: {monitor} · {validas[situacao]}", "presenca")
    destino = "painel" if request.POST.get("voltar_para") == "painel" else "monitores"
    return redirect(f"{reverse(destino)}?data={data.isoformat()}")


@login_required
@require_POST
@exige("presenca")
def registrar_permuta(request):
    data = data_da_tela(request)
    sai = Monitor.objects.filter(pk=request.POST.get("sai") or 0).first()
    entra = Monitor.objects.filter(pk=request.POST.get("entra") or 0, ativo=True).first()
    if not sai or not entra or sai.pk == entra.pk:
        messages.error(request, "Escolha quem sai e quem entra (pessoas diferentes).")
        return voltar(data)
    if sai.pk not in {m.pk for m in monitores_de_servico(data)}:
        messages.error(request, f"{sai} não está de serviço em {data:%d/%m}.")
        return voltar(data)
    if entra.pk in {m.pk for m in monitores_de_servico(data)}:
        messages.error(request, f"{entra} já está de serviço em {data:%d/%m}.")
        return voltar(data)
    Permuta.objects.create(data=data, sai=sai, entra=entra, motivo=request.POST.get("motivo", "")[:150], registrado_por=request.user)
    registrar(request.user, f"Permuta {data:%d/%m}: sai {sai}, entra {entra}", "presenca")
    messages.success(request, f"Permuta registrada: {entra} assume o serviço de {sai} em {data:%d/%m}.")
    return voltar(data)


@login_required
@require_POST
@exige("presenca")
def desfazer_permuta(request, permuta_id):
    p = get_object_or_404(Permuta, pk=permuta_id)
    registrar(request.user, f"Permuta desfeita: {p}", "presenca")
    Presenca.objects.filter(monitor=p.entra, data=p.data).delete()
    p.delete()
    messages.success(request, "Permuta desfeita.")
    return voltar(p.data)


@login_required
@require_POST
@exige("configurar")
def ajustar_grades(request):
    data = data_da_tela(request)
    cfg = Configuracao.atual()
    try:
        estilo = int(request.POST.get("estilo_grade", cfg.estilo_grade))
    except ValueError:
        estilo = cfg.estilo_grade
    if estilo not in dict(Configuracao.ESTILOS_GRADE):
        messages.error(request, "Estilo inválido.")
        return voltar(data)
    ref = ler_data(request.POST.get("data_referencia"), padrao=cfg.data_referencia_grade_a)
    mudou = (estilo, ref) != (cfg.estilo_grade, cfg.data_referencia_grade_a)
    cfg.estilo_grade, cfg.data_referencia_grade_a = estilo, ref
    cfg.save()
    if mudou:
        registrar(request.user, f"Grades dos monitores: {dict(Configuracao.ESTILOS_GRADE)[estilo]}, Grade A de serviço em {ref:%d/%m/%Y}")
        messages.success(request, "Estilo das grades atualizado.")
    return voltar(data)


@login_required
@require_POST
@exige("cadastros")
def mudar_grade(request, monitor_id):
    m = get_object_or_404(Monitor, pk=monitor_id)
    nova = request.POST.get("grade", "")
    if nova in dict(Monitor.GRADES) and nova != m.grade:
        antiga = m.grade
        m.grade = nova
        m.save()
        registrar(request.user, f"{m} passou da Grade {antiga} para a Grade {nova}", "cadastro")
    return voltar(data_da_tela(request))
