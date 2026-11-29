from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import IntegrityError, transaction
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from alunos.models import Aluno
from core.models import Configuracao, registrar
from core.permissoes import exige, exige_tela
from core.utils import hoje
from monitores.models import Monitor, grade_do_dia

from .models import Cautela, Item, TipoMaterial


@login_required
@exige_tela("material")
def tela(request):
    cfg = Configuracao.atual()
    grade = grade_do_dia(hoje())
    monitores = sorted(Monitor.objects.filter(ativo=True), key=lambda m: (m.grade != grade, m.nome_guerra))

    tipos = TipoMaterial.objects.annotate(
        total=Count("itens", filter=Q(itens__em_uso=True), distinct=True),
        em_cautela=Count("itens__cautelas", filter=Q(itens__cautelas__devolucao__isnull=True), distinct=True),
    )
    ocupados = set(Cautela.objects.filter(devolucao__isnull=True).values_list("item_id", flat=True))
    disponiveis_por_tipo = []
    for t in tipos:
        t.disponiveis = t.total - t.em_cautela
        itens = [i for i in t.itens.filter(em_uso=True) if i.pk not in ocupados]
        disponiveis_por_tipo.append({"tipo": t, "itens": itens})

    abertas = list(
        Cautela.objects.filter(devolucao__isnull=True)
        .select_related("item__tipo", "aluno", "entregue_por").order_by("retirada")
    )
    for c in abertas:
        c.dias = (hoje() - timezone.localtime(c.retirada).date()).days
        c.atrasada = c.dias >= cfg.dias_alerta_cautela

    aluno_sel = None
    historico = []
    if request.GET.get("aluno"):
        aluno_sel = Aluno.objects.filter(pk=request.GET["aluno"]).first()
        if aluno_sel:
            historico = aluno_sel.cautelas.select_related("item__tipo", "entregue_por", "recebido_por")

    return render(request, "materiais/tela.html", {
        "tipos": tipos,
        "disponiveis_por_tipo": disponiveis_por_tipo,
        "abertas": abertas,
        "alunos": Aluno.objects.filter(ativo=True),
        "monitores": monitores,
        "aluno_sel": aluno_sel,
        "historico": historico,
        "aba": "material",
    })


@login_required
@require_POST
@exige("material")
def cautelar(request):
    aluno = Aluno.objects.filter(pk=request.POST.get("aluno") or 0, ativo=True).first()
    ids = request.POST.getlist("itens")
    entregue_por = Monitor.objects.filter(pk=request.POST.get("entregue_por") or 0).first()
    if not aluno:
        messages.error(request, "Escolha o aluno que está retirando o material.")
        return redirect("material")
    if not ids:
        messages.error(request, "Marque ao menos um item.")
        return redirect("material")

    itens = list(Item.objects.filter(pk__in=ids, em_uso=True).select_related("tipo"))
    agora = timezone.now()
    try:
        with transaction.atomic():
            for item in itens:
                Cautela.objects.create(
                    item=item, aluno=aluno, retirada=agora,
                    entregue_por=entregue_por, registrado_por=request.user,
                    observacao=request.POST.get("observacao", "")[:200],
                )
    except IntegrityError:
        messages.error(request, "Um dos itens já foi cautelado por outra pessoa agora há pouco. Confira a lista e tente de novo.")
        return redirect("material")

    descricao = ", ".join(str(i) for i in itens)
    registrar(request.user, f"Cautela: {aluno} retirou {descricao}", "material")
    messages.success(request, f"Cautela registrada: {aluno} retirou {descricao}.")
    return redirect("material")


@login_required
@require_POST
@exige("material")
def devolver(request, cautela_id):
    c = get_object_or_404(Cautela.objects.select_related("item__tipo", "aluno"), pk=cautela_id, devolucao__isnull=True)
    c.devolucao = timezone.now()
    c.recebido_por = Monitor.objects.filter(pk=request.POST.get("recebido_por") or 0).first()
    c.save()
    registrar(request.user, f"Devolução: {c.aluno} devolveu {c.item}", "material")
    messages.success(request, f"{c.item} devolvido por {c.aluno}.")
    destino = request.POST.get("voltar_para")
    if destino == "painel":
        return redirect("painel")
    return redirect(f"{reverse('material')}?aluno={request.POST.get('aluno_sel', '')}" if request.POST.get("aluno_sel") else "material")
