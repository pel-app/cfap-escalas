from datetime import timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from alunos.models import Aluno
from core.models import Configuracao, registrar
from core.permissoes import exige, exige_tela
from core.utils import DIAS_SEMANA, contexto_data, data_da_tela
from monitores.models import grade_do_dia

from . import regras
from .models import Funcao, Servico


def voltar(data):
    return redirect(f"{reverse('escala')}?data={data.isoformat()}")


@login_required
@exige_tela("escala")
def tela(request):
    data = data_da_tela(request)
    ctx = contexto_data(data)
    p = regras.Planejador(data, data + timedelta(days=6))
    funcoes = p.funcoes

    servicos = {(s.funcao_id, s.vaga): s for s in Servico.objects.filter(data=data).select_related("aluno")}
    tem_escala = bool(servicos)
    linhas = []
    for f in funcoes:
        vagas = []
        for v in range(1, f.vagas + 1):
            s = servicos.get((f.pk, v))
            atual = s.aluno if s else None
            estado = ""
            if atual:
                sit = p.situacao(atual.pk, data, f)
                estado = "bloqueio" if p.impedimento(atual.pk, data) else ("aviso" if sit.nivel == "aviso" else "")
            vagas.append({
                "numero": v,
                "atual": atual,
                "estado": estado,
                "opcoes": regras.opcoes_da_vaga(data, f, atual, p),
            })
        linhas.append({"funcao": f, "vagas": vagas})

    # visão dos próximos 7 dias
    dias = [data + timedelta(days=k) for k in range(7)]
    semana_servicos = Servico.objects.filter(data__range=(dias[0], dias[-1]), aluno__isnull=False).select_related("aluno")
    mapa = {}
    for s in semana_servicos:
        mapa.setdefault((s.funcao_id, s.data), []).append(s)
    datas_com_escala = set(Servico.objects.filter(data__range=(dias[0], dias[-1])).values_list("data", flat=True))
    semana = {
        "dias": [{"data": d, "iso": d.isoformat(), "dia_semana": DIAS_SEMANA[d.weekday()], "grade": grade_do_dia(d)} for d in dias],
        "linhas": [
            {
                "funcao": f,
                "celulas": [
                    {
                        "tem_escala": d in datas_com_escala,
                        "alunos": [
                            {"aluno": s.aluno, "impedido": bool(p.impedimento(s.aluno_id, d))}
                            for s in sorted(mapa.get((f.pk, d), []), key=lambda s: s.vaga)
                        ],
                    }
                    for d in dias
                ],
            }
            for f in funcoes
        ],
    }

    ctx.update({
        "linhas": linhas,
        "tem_escala": tem_escala,
        "conflitos": regras.conflitos(data, p),
        "semana": semana,
        "config": Configuracao.atual(),
        "aba": "escala",
    })
    return render(request, "escalas/tela.html", ctx)


@login_required
@require_POST
@exige("escala_gerar")
def gerar(request):
    data = data_da_tela(request)
    regras.gerar_dia(data, request.user)
    messages.success(request, f"Escala de {data:%d/%m} gerada. Alunos com impedimento ficaram de fora.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_gerar")
def gerar_semana(request):
    data = data_da_tela(request)
    gerados = regras.gerar_periodo(data, 7, request.user)
    if gerados:
        messages.success(request, f"{len(gerados)} escala(s) gerada(s). Dias que já tinham escala não foram alterados.")
    else:
        messages.warning(request, "Os 7 dias já têm escala. Use “Refazer escala do dia” para recriar um dia específico.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_gerar")
def apagar(request):
    data = data_da_tela(request)
    regras.apagar_dia(data, request.user)
    messages.success(request, f"Escala de {data:%d/%m} apagada.")
    return voltar(data)


@login_required
@require_POST
@exige("escala_editar")
def definir_vaga(request):
    data = data_da_tela(request)
    funcao = get_object_or_404(Funcao, pk=request.POST.get("funcao"))
    vaga = int(request.POST.get("vaga", 0))
    if not 1 <= vaga <= funcao.vagas:
        messages.error(request, "Vaga inválida.")
        return voltar(data)
    aluno_id = request.POST.get("aluno")
    aluno = get_object_or_404(Aluno, pk=aluno_id) if aluno_id else None
    ok, msg = regras.definir_vaga(data, funcao, vaga, aluno, request.user)
    if msg:
        (messages.warning if ok else messages.error)(request, msg)
    return voltar(data)


@login_required
@require_POST
@exige("escala_editar")
def substituir(request, servico_id):
    servico = get_object_or_404(Servico.objects.select_related("funcao", "aluno"), pk=servico_id)
    ok, msg = regras.substituir(servico, request.user)
    (messages.success if ok else messages.warning)(request, msg)
    destino = request.POST.get("voltar_para")
    if destino == "painel":
        return redirect(f"{reverse('painel')}?data={request.POST.get('data', servico.data.isoformat())}")
    return voltar(servico.data)


@login_required
@require_POST
@exige("configurar")
def ajustar_folga(request):
    data = data_da_tela(request)
    try:
        n = max(0, min(7, int(request.POST.get("folga_minima", ""))))
    except ValueError:
        messages.error(request, "Informe um número de dias entre 0 e 7.")
        return voltar(data)
    cfg = Configuracao.atual()
    cfg.folga_minima = n
    cfg.save()
    registrar(request.user, f"Folga mínima entre serviços ajustada para {n} dias")
    messages.success(request, f"Folga mínima ajustada para {n} dias.")
    return voltar(data)
