from datetime import datetime, time, timedelta

from django.contrib import messages
from django.contrib.auth import views as auth_views
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse_lazy
from django.utils import timezone
from django.views.decorators.http import require_POST

from core.models import registrar
from core.permissoes import (
    ACOES, ALUNO, DELEGACAO_MAX_HORAS, DELEGAVEIS, PERFIS, exige, exige_tela, pelo_perfil,
)
from core.utils import hoje
from escalas.models import Servico

from .models import Acesso, Delegacao, nome_usuario


def fim_padrao():
    """Delegação padrão: até as 08h do dia seguinte (troca de serviço)."""
    amanha = hoje() + timedelta(days=1)
    return timezone.make_aware(datetime.combine(amanha, time(8, 0)))


@login_required
@exige_tela("acessos")
def tela(request):
    user = request.user
    delegaveis = [(a, ACOES[a][0]) for a in DELEGAVEIS if pelo_perfil(user, a)]

    # alunos com usuário; os escalados hoje aparecem primeiro (ex.: Aluno de Dia)
    escalados = {
        s.aluno_id: s.funcao.nome
        for s in Servico.objects.filter(data=hoje(), aluno__isnull=False).select_related("funcao")
    }
    acessos_alunos = Acesso.objects.filter(aluno__isnull=False, usuario__is_active=True).select_related("aluno", "usuario")
    opcoes = sorted(
        [{"usuario": a.usuario, "aluno": a.aluno, "funcao_hoje": escalados.get(a.aluno_id)} for a in acessos_alunos],
        key=lambda o: (o["funcao_hoje"] is None, o["aluno"].numero),
    )

    agora = timezone.now()
    ativas = Delegacao.objects.filter(revogada_em__isnull=True, fim__gt=agora).select_related("usuario", "delegante")
    historico = Delegacao.objects.exclude(pk__in=ativas).select_related("usuario", "delegante", "revogada_por")[:30]

    usuarios = []
    for u in User.objects.filter(is_active=True).prefetch_related("groups").select_related("acesso", "acesso__monitor", "acesso__aluno").order_by("username"):
        usuarios.append({
            "u": u, "nome": nome_usuario(u),
            "perfis": "Administrador geral" if u.is_superuser else (", ".join(g.name for g in u.groups.all()) or "Consulta"),
            "trocar_senha": getattr(getattr(u, "acesso", None), "deve_trocar_senha", False) if hasattr(u, "acesso") else False,
        })

    matriz = [
        {"acao": a, "descricao": d, "perfis": [p in ps for p in PERFIS if p != ALUNO], "delegavel": a in DELEGAVEIS}
        for a, (d, ps) in ACOES.items()
    ]

    return render(request, "acessos/tela.html", {
        "delegaveis": delegaveis,
        "opcoes": opcoes,
        "fim_padrao": timezone.localtime(fim_padrao()).strftime("%Y-%m-%dT%H:%M"),
        "max_horas": DELEGACAO_MAX_HORAS,
        "ativas": ativas,
        "historico": historico,
        "usuarios": usuarios,
        "perfis_matriz": [p for p in PERFIS if p != ALUNO],
        "matriz": matriz,
        "aba": "acessos",
    })


@login_required
@require_POST
@exige("delegar")
def delegar(request):
    user = request.user
    aluno_user = User.objects.filter(pk=request.POST.get("usuario") or 0, acesso__aluno__isnull=False, is_active=True).first()
    acoes = [a for a in request.POST.getlist("acoes") if a in DELEGAVEIS and pelo_perfil(user, a)]
    funcao = request.POST.get("funcao", "").strip()[:120]
    try:
        fim = timezone.make_aware(datetime.fromisoformat(request.POST.get("fim", "")))
    except ValueError:
        fim = None

    erros = []
    if not aluno_user:
        erros.append("escolha o aluno")
    if not acoes:
        erros.append("marque ao menos uma tarefa")
    if not funcao:
        erros.append("informe o motivo ou a função")
    agora = timezone.now()
    if fim is None or fim <= agora:
        erros.append("o término precisa ser no futuro")
    elif fim > agora + timedelta(hours=DELEGACAO_MAX_HORAS):
        erros.append(f"a delegação pode durar no máximo {DELEGACAO_MAX_HORAS} horas")
    if erros:
        messages.error(request, "Não foi possível delegar: " + "; ".join(erros) + ".")
        return redirect("acessos")

    d = Delegacao.objects.create(delegante=user, usuario=aluno_user, acoes=acoes, funcao=funcao, inicio=agora, fim=fim)
    tarefas = ", ".join(ACOES[a][0].lower() for a in acoes)
    registrar(user, f"Delegação: {nome_usuario(aluno_user)} ({funcao}) pode {tarefas} até {timezone.localtime(fim):%d/%m %H:%M}", "acesso")
    messages.success(request, f"{nome_usuario(aluno_user)} recebeu a delegação até {timezone.localtime(d.fim):%d/%m às %H:%M}.")
    return redirect("acessos")


@login_required
@require_POST
def revogar(request, delegacao_id):
    d = get_object_or_404(Delegacao, pk=delegacao_id, revogada_em__isnull=True)
    # quem delegou, ou um administrador, pode revogar
    if d.delegante_id != request.user.pk and not pelo_perfil(request.user, "cadastros"):
        messages.error(request, "Só quem delegou ou um administrador pode revogar esta delegação.")
        return redirect("acessos")
    d.revogada_em = timezone.now()
    d.revogada_por = request.user
    d.save()
    registrar(request.user, f"Delegação revogada: {nome_usuario(d.usuario)} ({d.funcao})", "acesso")
    messages.success(request, f"Delegação de {nome_usuario(d.usuario)} revogada.")
    return redirect("acessos")


class TrocarSenhaView(auth_views.PasswordChangeView):
    template_name = "acessos/trocar_senha.html"
    success_url = reverse_lazy("painel")

    def form_valid(self, form):
        resposta = super().form_valid(form)
        Acesso.objects.filter(usuario=self.request.user).update(deve_trocar_senha=False)
        registrar(self.request.user, f"Senha alterada por {nome_usuario(self.request.user)}", "acesso")
        messages.success(self.request, "Senha alterada.")
        return resposta
