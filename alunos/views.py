from datetime import date, timedelta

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

from .alteracoes import ler_lista, periodo_por_dias
from .models import DIA_A_MAIS, Aluno, Impedimento, Pelotao


class ImpedimentoForm(forms.Form):
    """Lançar uma alteração. O término pode ser dado pela data ou por “quantos dias”."""

    numero = forms.IntegerField(label="Número do aluno", min_value=1,
                                widget=forms.NumberInput(attrs={"placeholder": "1018", "inputmode": "numeric"}))
    tipo = forms.ChoiceField(label="Alteração", choices=Impedimento.TIPOS)
    detalhe = forms.CharField(label="Detalhe (opcional)", required=False, max_length=80,
                              widget=forms.TextInput(attrs={"placeholder": "Ex.: curso externo. Sem diagnóstico/CID"}))
    inicio = forms.DateField(label="Início", widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    dias = forms.IntegerField(label="Quantos dias", required=False, min_value=1, max_value=365,
                              widget=forms.NumberInput(attrs={"placeholder": "ou o término →"}))
    fim = forms.DateField(label="Término (último dia)", required=False,
                          widget=forms.DateInput(attrs={"type": "date"}, format="%Y-%m-%d"))
    documento = forms.CharField(label="Documento (opcional)", required=False, max_length=120,
                                widget=forms.TextInput(attrs={"placeholder": "Atestado, BI, ordem de serviço"}))

    def clean_numero(self):
        n = self.cleaned_data["numero"]
        self.aluno = Aluno.objects.filter(numero=n, ativo=True).first()
        if not self.aluno:
            raise forms.ValidationError(f"Não há aluno ativo com o número {n}.")
        return n

    def clean(self):
        d = super().clean()
        ini = d.get("inicio")
        if ini:
            if d.get("dias"):
                d["fim"] = periodo_por_dias(ini, d["dias"])
            elif not d.get("fim"):
                d["fim"] = ini
            if d["fim"] < ini:
                self.add_error("fim", "O término precisa ser igual ou depois do início.")
        return d

    def criar(self, usuario):
        d = self.cleaned_data
        return Impedimento.objects.create(aluno=self.aluno, tipo=d["tipo"], detalhe=d.get("detalhe", "").upper(),
                                          inicio=d["inicio"], fim=d["fim"], documento=d.get("documento", ""),
                                          criado_por=usuario)


def _avisar_escalas(request, imps):
    """Depois de lançar alterações: avisa se o aluno já estava numa escala pronta do período."""
    avisos = []
    for imp in imps:
        for s in Servico.objects.filter(aluno=imp.aluno, data__range=(imp.inicio, imp.fim)).select_related("funcao"):
            avisos.append(f"{imp.aluno} em {s.data:%d/%m} ({s.funcao.nome}{' – sobreaviso' if s.tipo == 'sobreaviso' else ''})")
    if avisos:
        messages.warning(request, "Atenção: já estava(m) escalado(s): " + "; ".join(avisos)
                         + ". Abra a escala do dia e use “Substituir” (o sobreaviso entra).")


@login_required
@exige_tela("alunos")
def tela(request, form=None, previa=None, texto_lista=""):
    data = data_da_tela(request)
    ctx = contexto_data(data)
    p = regras.Planejador(data)

    impedimentos = Impedimento.objects.filter(fim__gte=data - timedelta(days=DIA_A_MAIS)).select_related("aluno").order_by("inicio")
    for i in impedimentos:
        i.em_curso = i.inicio <= data
    indisponiveis = [i for i in impedimentos if i.em_curso]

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
        "form": form or ImpedimentoForm(initial={"inicio": data}),
        "impedimentos": impedimentos,
        "indisponiveis": indisponiveis,
        "previa": previa,
        "texto_lista": texto_lista,
        "tipos": Impedimento.TIPOS,
        "efetivo": efetivo,
        "janela": regras.JANELA_CARGA,
        "aba": "alunos",
    })
    return render(request, "alunos/tela.html", ctx)


def _voltar_alunos(request):
    return redirect(f"{reverse('alunos')}?data={data_da_tela(request).isoformat()}")


@login_required
@require_POST
@exige("impedimento")
def registrar_impedimento(request):
    form = ImpedimentoForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Confira os campos destacados.")
        return tela(request, form=form)
    imp = form.criar(request.user)
    registrar(request.user, f"Alteração: {imp.aluno} · {imp.motivo}", "impedimento")
    messages.success(request, f"Alteração registrada. {imp.aluno} fica fora da escala de {imp.inicio:%d/%m} a "
                              f"{imp.fim:%d/%m} e pode ser escalado a partir de {imp.volta_em:%d/%m}.")
    _avisar_escalas(request, [imp])
    return _voltar_alunos(request)


@login_required
@require_POST
@exige("impedimento")
def alteracoes_lista(request):
    """Colar uma lista: primeiro mostra a prévia para conferir; depois registra as linhas marcadas."""
    data = data_da_tela(request)
    if request.POST.get("acao") != "salvar":
        texto = request.POST.get("texto", "")
        ativos = {a.numero: a for a in Aluno.objects.filter(ativo=True)}
        previa = ler_lista(texto, data, ativos)
        if not previa:
            messages.error(request, "Nenhuma alteração reconhecida. Use uma por linha, com o número do aluno.")
        return tela(request, previa=previa, texto_lista=texto)

    criadas = []
    tipos_validos = dict(Impedimento.TIPOS)
    for i in range(int(request.POST.get("total", 0) or 0)):
        if not request.POST.get(f"marcar_{i}"):
            continue
        aluno = Aluno.objects.filter(numero=request.POST.get(f"numero_{i}") or 0, ativo=True).first()
        tipo = request.POST.get(f"tipo_{i}")
        try:
            ini = date.fromisoformat(request.POST.get(f"inicio_{i}", ""))
            fim = date.fromisoformat(request.POST.get(f"fim_{i}", ""))
        except ValueError:
            continue
        if not aluno or tipo not in tipos_validos or fim < ini:
            continue
        criadas.append(Impedimento.objects.create(
            aluno=aluno, tipo=tipo, detalhe=request.POST.get(f"detalhe_{i}", "")[:80].upper(),
            inicio=ini, fim=fim, criado_por=request.user,
        ))
    for imp in criadas:
        registrar(request.user, f"Alteração (lista): {imp.aluno} · {imp.motivo}", "impedimento")
    if criadas:
        messages.success(request, f"{len(criadas)} alteração(ões) registrada(s).")
        _avisar_escalas(request, criadas)
    else:
        messages.error(request, "Nenhuma linha marcada ou válida.")
    return _voltar_alunos(request)


@login_required
@require_POST
@exige("impedimento")
def voltou_hoje(request, impedimento_id):
    """O aluno voltou antes do previsto: a alteração termina ontem; hoje é o dia a mais e ele pode ser escalado amanhã."""
    imp = get_object_or_404(Impedimento, pk=impedimento_id)
    hoje = data_da_tela(request)
    if imp.inicio >= hoje:
        registrar(request.user, f"Alteração cancelada (voltou antes de começar): {imp}", "impedimento")
        imp.delete()
    else:
        imp.fim = hoje - timedelta(days=1)
        imp.save(update_fields=["fim"])
        registrar(request.user, f"Alteração encerrada (voltou em {hoje:%d/%m}): {imp}", "impedimento")
    volta = hoje if imp.pk is None else imp.volta_em
    messages.success(request, f"{imp.aluno} pode ser escalado a partir de {volta:%d/%m}.")
    return _voltar_alunos(request)


@login_required
@require_POST
@exige("impedimento")
def encerrar_impedimento(request, impedimento_id):
    imp = get_object_or_404(Impedimento, pk=impedimento_id)
    registrar(request.user, f"Alteração removida (lançada por engano): {imp}", "impedimento")
    imp.delete()
    messages.success(request, "Alteração removida.")
    return _voltar_alunos(request)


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
