from datetime import timedelta

from django import forms
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.views.decorators.http import require_POST

from core.models import registrar
from core.permissoes import exige, exige_tela
from core.utils import contexto_data, data_da_tela
from escalas import regras
from escalas.models import Servico

from .models import Aluno, Impedimento, Pelotao


class ImpedimentoForm(forms.ModelForm):
    class Meta:
        model = Impedimento
        fields = ["aluno", "tipo", "inicio", "fim", "documento"]
        widgets = {
            "inicio": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "fim": forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"),
            "documento": forms.TextInput(attrs={"placeholder": "Atestado, BI, ordem de serviço"}),
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["aluno"].queryset = Aluno.objects.filter(ativo=True)
        self.fields["aluno"].empty_label = "Selecione o aluno"


@login_required
@exige_tela("alunos")
def tela(request, form=None):
    data = data_da_tela(request)
    ctx = contexto_data(data)
    p = regras.Planejador(data)

    impedimentos = Impedimento.objects.filter(fim__gte=data).select_related("aluno").order_by("inicio")
    for i in impedimentos:
        i.em_curso = i.inicio <= data

    inicio_carga = data - timedelta(days=regras.JANELA_CARGA)
    alunos = Aluno.objects.filter(ativo=True).select_related("pelotao__companhia").annotate(
        material=Count("cautelas", filter=Q(cautelas__devolucao__isnull=True), distinct=True),
    )
    efetivo = []
    for a in alunos:
        proximo = (
            Servico.objects.filter(aluno=a, data__gt=data, tipo="titular")
            .order_by("data").values_list("data", flat=True).first()
        )
        efetivo.append({
            "aluno": a,
            "impedimento": p.impedimento(a.pk, data),
            "funcao_hoje": p.servico_em(a.pk, data),
            "carga": p.carga(a.pk, data),
            "ultimo": p.ultimo_servico(a.pk, data),
            "proximo": proximo,
        })

    ctx.update({
        "form": form or ImpedimentoForm(initial={"inicio": data, "fim": data}),
        "impedimentos": impedimentos,
        "efetivo": efetivo,
        "janela": regras.JANELA_CARGA,
        "aba": "alunos",
    })
    return render(request, "alunos/tela.html", ctx)


@login_required
@require_POST
@exige("impedimento")
def registrar_impedimento(request):
    form = ImpedimentoForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Confira os campos destacados.")
        return tela(request, form=form)
    imp = form.save(commit=False)
    imp.criado_por = request.user
    imp.save()
    registrar(request.user, f"Impedimento: {imp.aluno} · {imp.get_tipo_display()} de {imp.inicio:%d/%m} a {imp.fim:%d/%m}", "impedimento")

    afetados = Servico.objects.filter(aluno=imp.aluno, data__range=(imp.inicio, imp.fim)).select_related("funcao")
    if afetados:
        lista = ", ".join(f"{s.data:%d/%m} ({s.funcao.nome})" for s in afetados)
        messages.warning(
            request,
            f"Impedimento registrado. Atenção: {imp.aluno} já estava escalado em {lista}. "
            "Use “Substituir pelo sobreaviso” no Painel ou na Escala.",
        )
    else:
        messages.success(request, f"Impedimento registrado. {imp.aluno} fica fora da escala de {imp.inicio:%d/%m} a {imp.fim:%d/%m}.")
    return redirect(f"{reverse('alunos')}?data={data_da_tela(request).isoformat()}")


@login_required
@require_POST
@exige("impedimento")
def encerrar_impedimento(request, impedimento_id):
    imp = get_object_or_404(Impedimento, pk=impedimento_id)
    registrar(request.user, f"Impedimento removido: {imp}", "impedimento")
    imp.delete()
    messages.success(request, "Impedimento removido.")
    return redirect(f"{reverse('alunos')}?data={data_da_tela(request).isoformat()}")


@login_required
def minha_ficha(request):
    """Página inicial do aluno: a própria ficha e as delegações que recebeu."""
    acesso = getattr(request.user, "acesso", None) if hasattr(request.user, "acesso") else None
    if not acesso or not acesso.aluno_id:
        messages.info(request, "Seu usuário não está vinculado a um aluno.")
        return redirect("painel")
    return ficha(request, acesso.aluno_id)


@login_required
def ficha(request, aluno_id):
    """Tudo sobre um aluno em uma tela: para o comando conferir."""
    from core.models import RegistroAlteracao
    from core.utils import hoje
    from materiais.models import Cautela

    from core.permissoes import e_so_aluno

    aluno = get_object_or_404(Aluno, pk=aluno_id)
    if e_so_aluno(request.user):
        proprio = getattr(getattr(request.user, "acesso", None), "aluno_id", None)
        if proprio != aluno.pk:
            return redirect("minha_ficha")
    dia = hoje()
    p = regras.Planejador(dia)
    servicos = Servico.objects.filter(aluno=aluno).select_related("funcao", "companhia").order_by("-data")
    passados = [s for s in servicos if s.data < dia]
    futuros = sorted([s for s in servicos if s.data >= dia], key=lambda s: s.data)
    cautelas = Cautela.objects.filter(aluno=aluno).select_related("item__tipo", "entregue_por", "recebido_por")
    return render(request, "alunos/ficha.html", {
        "aluno": aluno,
        "impedimento_hoje": p.impedimento(aluno.pk, dia),
        "funcao_hoje": p.servico_em(aluno.pk, dia),
        "carga": p.carga(aluno.pk, dia),
        "janela": regras.JANELA_CARGA,
        "funcoes_cumpridas": sorted(
            {s.funcao.nome: sum(1 for x in passados if x.funcao_id == s.funcao_id and x.tipo == "titular")
             for s in passados if s.tipo == "titular"}.items()),
        "total_servicos": sum(1 for s in passados if s.tipo == "titular"),
        "total_sobreavisos": sum(1 for s in passados if s.tipo == "sobreaviso"),
        "futuros": futuros,
        "passados": passados[:40],
        "impedimentos": aluno.impedimentos.order_by("-inicio"),
        "material_atual": [c for c in cautelas if c.devolucao is None],
        "historico_material": cautelas[:40],
        "registros": RegistroAlteracao.objects.filter(texto__contains=str(aluno)).select_related("usuario")[:30],
        "aba": "minha" if e_so_aluno(request.user) else "alunos",
    })


def _dados_do_form(request):
    """Lê e valida os campos do formulário de aluno. Devolve (dados, erro)."""
    from .models import pelotao_do_numero

    try:
        numero = int(request.POST.get("numero", "").strip())
    except ValueError:
        return None, "Informe o número do aluno (só algarismos)."
    nome = request.POST.get("nome_guerra", "").strip().upper()
    if not nome:
        return None, "Informe o nome de guerra."
    pel_txt = request.POST.get("pelotao", "").strip()
    pel_num = int(pel_txt) if pel_txt.isdigit() else pelotao_do_numero(numero)
    pelotao = Pelotao.objects.filter(numero=pel_num).first()
    if pelotao is None:
        return None, f"O {pel_num}º pelotão não está cadastrado. Cadastre-o em Cadastros › Pelotões ou informe outro."
    return {"numero": numero, "nome_guerra": nome, "pelotao": pelotao,
            "nome_completo": request.POST.get("nome_completo", "").strip().upper()}, ""


@login_required
@require_POST
@exige("cadastros")
def cadastrar(request):
    dados, erro = _dados_do_form(request)
    if erro:
        messages.error(request, erro)
        return redirect("alunos")
    existente = Aluno.objects.filter(numero=dados["numero"]).first()
    if existente:
        messages.error(request, f"Já existe {existente} com esse número. Para mudar os dados, abra a ficha dele.")
        return redirect("aluno_ficha", existente.pk)
    aluno = Aluno.objects.create(**dados)
    registrar(request.user, f"Cadastro: aluno {aluno} incluído ({aluno.pelotao})", "cadastro")
    messages.success(request, f"{aluno} cadastrado no {aluno.pelotao}.")
    return redirect("alunos")


@login_required
@require_POST
@exige("cadastros")
def editar(request, aluno_id):
    aluno = get_object_or_404(Aluno, pk=aluno_id)
    dados, erro = _dados_do_form(request)
    if erro:
        messages.error(request, erro)
        return redirect("aluno_ficha", aluno.pk)
    if Aluno.objects.filter(numero=dados["numero"]).exclude(pk=aluno.pk).exists():
        messages.error(request, f"O número {dados['numero']} já pertence a outro aluno.")
        return redirect("aluno_ficha", aluno.pk)
    antes = str(aluno)
    for k, v in dados.items():
        setattr(aluno, k, v)
    aluno.ativo = request.POST.get("ativo") == "on"
    aluno.save()
    registrar(request.user, f"Cadastro: aluno {antes} alterado para {aluno} ({aluno.pelotao}{'' if aluno.ativo else ', desligado'})", "cadastro")
    messages.success(request, "Dados do aluno salvos." + ("" if aluno.ativo else " O aluno foi desligado e sai das próximas escalas geradas."))
    return redirect("aluno_ficha", aluno.pk)
