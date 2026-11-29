"""
Perfis de acesso e delegações.  ← PARA MUDAR QUEM PODE O QUÊ, MEXA AQUI.

PERFIS (escolhidos em Cadastros > Usuários > Grupos):

- Comando ............. vê TUDO, não altera nada (modo consulta).
- Administrador ....... faz tudo: cadastros, usuários, gerar escala, configurações.
- Monitor ............. presença, impedimentos, ajustes na escala, cautela; pode delegar.
- Reserva de material . cautela e devolução de material.
- Aluno ............... vê só a própria ficha. Só faz algo se receber uma DELEGAÇÃO.

DELEGAÇÃO: um Monitor ou Administrador dá a um aluno, por tempo limitado,
uma ou mais ações da lista DELEGAVEIS — e só as que ele mesmo pode fazer.
Tudo o que o aluno fizer fica no registro como "por delegação de ...".

O superusuário (criado no terminal) pode tudo. Usuário sem perfil só consulta.
"""

from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect
from django.utils import timezone

COMANDO = "Comando"
ADMINISTRADOR = "Administrador"
MONITOR = "Monitor"
RESERVA = "Reserva de material"
ALUNO = "Aluno"
PERFIS = [COMANDO, ADMINISTRADOR, MONITOR, RESERVA, ALUNO]

# ação -> (descrição, perfis que podem executá-la)
ACOES = {
    "escala_gerar": ("Gerar, refazer e apagar a escala de alunos", {ADMINISTRADOR}),
    "escala_editar": ("Trocar aluno na escala e substituir pelo sobreaviso", {ADMINISTRADOR, MONITOR}),
    "presenca": ("Marcar presença dos monitores", {ADMINISTRADOR, MONITOR}),
    "impedimento": ("Registrar dispensas, licenças e outros impedimentos", {ADMINISTRADOR, MONITOR}),
    "material": ("Registrar cautela e devolução de material", {ADMINISTRADOR, MONITOR, RESERVA}),
    "delegar": ("Delegar tarefas a alunos", {ADMINISTRADOR, MONITOR}),
    "configurar": ("Alterar folga mínima e alternância das grades", {ADMINISTRADOR}),
    "cadastros": ("Cadastros: alunos, monitores, itens, funções e usuários", {ADMINISTRADOR}),
}

# Ações que podem ser delegadas a um aluno.
DELEGAVEIS = ["material", "impedimento", "escala_editar"]

# Duração máxima de uma delegação, em horas.
DELEGACAO_MAX_HORAS = 72

# Telas e o que é preciso para vê-las. "todos" = qualquer perfil, menos Aluno sem delegação.
TELAS = {
    "painel": None,
    "escala": "escala_editar",
    "monitores": None,
    "alunos": "impedimento",
    "material": "material",
    "relatorio": None,
    "registro": None,
    "acessos": None,
}


def perfis_do(user):
    if not user.is_authenticated:
        return set()
    if not hasattr(user, "_perfis_cfap"):
        user._perfis_cfap = set(user.groups.values_list("name", flat=True))
    return user._perfis_cfap


def e_so_aluno(user):
    """Usuário cujo único perfil é Aluno (acesso restrito)."""
    return user.is_authenticated and not user.is_superuser and perfis_do(user) == {ALUNO}


def pelo_perfil(user, acao):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return bool(perfis_do(user) & ACOES[acao][1])


def delegacoes_ativas(user):
    from acessos.models import Delegacao

    if not user.is_authenticated:
        return []
    if not hasattr(user, "_delegacoes_cfap"):
        user._delegacoes_cfap = list(
            Delegacao.objects.ativas().filter(usuario=user).select_related("delegante")
        )
    return user._delegacoes_cfap


def delegacao_para(user, acao):
    if acao not in DELEGAVEIS:
        return None
    for d in delegacoes_ativas(user):
        if acao in d.acoes:
            return d
    return None


def pode(user, acao):
    return pelo_perfil(user, acao) or delegacao_para(user, acao) is not None


def pode_ver_tela(user, tela):
    if not user.is_authenticated:
        return False
    if not e_so_aluno(user):
        return True
    exigida = TELAS.get(tela)
    return exigida is not None and delegacao_para(user, exigida) is not None


def exige(acao):
    """Decorador para views que alteram dados."""

    def decorador(view):
        @wraps(view)
        def envolvida(request, *args, **kwargs):
            user = request.user
            if not pelo_perfil(user, acao):
                deleg = delegacao_para(user, acao)
                if deleg is None:
                    messages.error(request, "Seu acesso não permite esta ação.")
                    return redirect(request.META.get("HTTP_REFERER") or "painel")
                user._via_delegacao = deleg  # o registro de alterações anota a delegação
            return view(request, *args, **kwargs)

        return envolvida

    return decorador


def exige_tela(tela):
    """Decorador para as telas: alunos só entram nas telas que a delegação libera."""

    def decorador(view):
        @wraps(view)
        def envolvida(request, *args, **kwargs):
            if not pode_ver_tela(request.user, tela):
                if e_so_aluno(request.user):
                    return redirect("minha_ficha")
                messages.error(request, "Seu acesso não permite abrir esta tela.")
                return redirect("painel")
            return view(request, *args, **kwargs)

        return envolvida

    return decorador


def contexto(request):
    """Disponibiliza {{ pode.<ação> }}, {{ telas.<tela> }} e {{ perfil }} nos templates."""
    user = request.user
    if not user.is_authenticated:
        return {}
    if user.is_superuser:
        perfil = "Administrador geral"
    else:
        perfil = ", ".join(sorted(perfis_do(user))) or "Consulta"
    delegs = delegacoes_ativas(user)
    return {
        "pode": {acao: pode(user, acao) for acao in ACOES},
        "telas": {t: pode_ver_tela(user, t) for t in TELAS},
        "perfil": perfil,
        "so_aluno": e_so_aluno(user),
        "minhas_delegacoes": delegs,
        "so_consulta": not any(pode(user, a) for a in ACOES),
        "agora": timezone.now(),
    }
