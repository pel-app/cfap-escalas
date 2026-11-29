"""
Perfis de acesso.

Cada usuário recebe um perfil (grupo) em Cadastros > Usuários:

- Comando ............. vê TUDO, não altera nada (modo consulta).
- Administrador ....... faz tudo, inclusive cadastros e geração da escala.
- Monitor ............. presença, impedimentos, ajustes e substituições na escala, cautela.
- Reserva de material . cautela e devolução de material.

Usuário sem perfil só consulta. O superusuário (criado no terminal) pode tudo.
Para mudar o que cada perfil pode fazer, altere o dicionário ACOES.
"""

from functools import wraps

from django.contrib import messages
from django.shortcuts import redirect

COMANDO = "Comando"
ADMINISTRADOR = "Administrador"
MONITOR = "Monitor"
RESERVA = "Reserva de material"
PERFIS = [COMANDO, ADMINISTRADOR, MONITOR, RESERVA]

# ação -> perfis que podem executá-la
ACOES = {
    "escala_gerar": {ADMINISTRADOR},                   # gerar, refazer e apagar escala
    "escala_editar": {ADMINISTRADOR, MONITOR},         # trocar aluno na vaga, substituir
    "presenca": {ADMINISTRADOR, MONITOR},              # marcar presença dos monitores
    "impedimento": {ADMINISTRADOR, MONITOR},           # registrar/remover impedimentos
    "material": {ADMINISTRADOR, MONITOR, RESERVA},     # cautela e devolução
    "configurar": {ADMINISTRADOR},                     # folga mínima, alternância das grades
}


def perfis_do(user):
    if not user.is_authenticated:
        return set()
    if not hasattr(user, "_perfis_cfap"):
        user._perfis_cfap = set(user.groups.values_list("name", flat=True))
    return user._perfis_cfap


def pode(user, acao):
    if not user.is_authenticated:
        return False
    if user.is_superuser:
        return True
    return bool(perfis_do(user) & ACOES[acao])


def exige(acao):
    """Decorador para views que alteram dados."""

    def decorador(view):
        @wraps(view)
        def envolvida(request, *args, **kwargs):
            if not pode(request.user, acao):
                messages.error(request, "Seu perfil permite apenas consultar esta informação.")
                return redirect(request.META.get("HTTP_REFERER") or "painel")
            return view(request, *args, **kwargs)

        return envolvida

    return decorador


def contexto(request):
    """Disponibiliza {{ pode.<ação> }} e {{ perfil }} em todos os templates."""
    user = request.user
    if not user.is_authenticated:
        return {}
    if user.is_superuser:
        perfil = "Administrador geral"
    else:
        perfil = ", ".join(sorted(perfis_do(user))) or "Consulta"
    return {
        "pode": {acao: pode(user, acao) for acao in ACOES},
        "perfil": perfil,
        "so_consulta": not any(pode(user, a) for a in ACOES),
    }
