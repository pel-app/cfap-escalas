from datetime import timedelta

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.shortcuts import render

from alunos.models import Aluno, Impedimento
from escalas import regras
from escalas.models import Funcao, Servico
from materiais.models import Cautela
from monitores.models import Monitor, Presenca

from .models import Configuracao, RegistroAlteracao
from .utils import contexto_data, data_da_tela, hoje


def montar_escala_do_dia(data):
    """Lista [(funcao, [servicos da função])] para exibir a escala do dia."""
    servicos = Servico.objects.filter(data=data).select_related("aluno", "funcao")
    por_funcao = {}
    for s in servicos:
        por_funcao.setdefault(s.funcao_id, []).append(s)
    return [(f, sorted(por_funcao.get(f.pk, []), key=lambda s: s.vaga)) for f in Funcao.objects.filter(ativa=True)]


@login_required
def painel(request):
    data = data_da_tela(request)
    ctx = contexto_data(data)
    cfg = Configuracao.atual()

    # monitores da grade de serviço
    monitores = list(Monitor.objects.filter(ativo=True, grade=ctx["grade"]))
    presencas = {p.monitor_id: p.situacao for p in Presenca.objects.filter(data=data)}
    for m in monitores:
        m.situacao = presencas.get(m.pk, "")
    contagem = {"presente": 0, "atraso": 0, "falta": 0, "dispensado": 0, "": 0}
    for m in monitores:
        contagem[m.situacao] += 1

    # escala de alunos
    planejador = regras.Planejador(data, data + timedelta(days=3))
    escala = montar_escala_do_dia(data)
    for _, servicos in escala:
        for s in servicos:
            s.impedimento = planejador.impedimento(s.aluno_id, data) if s.aluno_id else None
    total_vagas = sum(f.vagas for f, _ in escala)
    tem_escala = any(servicos for _, servicos in escala)

    # alertas dos próximos dias
    alertas = []
    for k in range(4):
        dia = data + timedelta(days=k)
        if not Servico.objects.filter(data=dia).exists():
            alertas.append({"tipo": "sem_escala", "data": dia})
            continue
        for c in regras.conflitos(dia, planejador):
            alertas.append({"tipo": "conflito", "data": dia, **c})
        abertas = regras.vagas_abertas(dia)
        if abertas:
            alertas.append({"tipo": "vagas", "data": dia, "quantidade": abertas})
    if data == hoje():
        sem_registro = [m for m in monitores if not m.situacao]
        if sem_registro:
            alertas.append({"tipo": "presenca", "monitores": sem_registro})
    limite = hoje() - timedelta(days=cfg.dias_alerta_cautela)
    for c in Cautela.objects.filter(devolucao__isnull=True, retirada__date__lte=limite).select_related("item__tipo", "aluno"):
        alertas.append({"tipo": "material", "cautela": c})

    indisponiveis = Aluno.objects.filter(ativo=True, impedimentos__in=Impedimento.objects.em(data)).distinct()
    cautelas_abertas = Cautela.objects.filter(devolucao__isnull=True)

    ctx.update({
        "monitores": monitores,
        "situacoes": Presenca.SITUACOES,
        "contagem": contagem,
        "presentes": contagem["presente"] + contagem["atraso"],
        "sem_registro": contagem[""],
        "escala": escala,
        "tem_escala": tem_escala,
        "total_vagas": total_vagas,
        "vagas_preenchidas": total_vagas - regras.vagas_abertas(data) if tem_escala else 0,
        "bloqueios_hoje": sum(1 for a in alertas if a.get("tipo") == "conflito" and a["data"] == data and a["nivel"] == "bloqueio"),
        "alertas": alertas,
        "indisponiveis": indisponiveis,
        "itens_em_cautela": cautelas_abertas.count(),
        "alunos_com_material": cautelas_abertas.values("aluno").distinct().count(),
        "registros": RegistroAlteracao.objects.select_related("usuario")[:10],
        "aba": "painel",
    })
    return render(request, "core/painel.html", ctx)


@login_required
def registro(request):
    pagina = Paginator(RegistroAlteracao.objects.select_related("usuario"), 50).get_page(request.GET.get("pagina"))
    return render(request, "core/registro.html", {"pagina": pagina, "aba": "registro"})
