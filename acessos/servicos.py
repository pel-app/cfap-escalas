"""Criação de usuários para monitores e alunos, com senha provisória."""

import secrets
import string

from django.contrib.auth.models import Group, User
from django.db import transaction

from core.models import registrar
from core.permissoes import ALUNO, MONITOR

from .models import Acesso

ALFABETO = "".join(c for c in string.ascii_lowercase + string.digits if c not in "il1o0")


def senha_provisoria():
    return "".join(secrets.choice(ALFABETO) for _ in range(8))


def _login_livre(base):
    login, n = base, 2
    while User.objects.filter(username=login).exists():
        login, n = f"{base}{n}", n + 1
    return login


@transaction.atomic
def criar_acesso(pessoa, quem_criou=None):
    """Cria o usuário de um Monitor ou Aluno. Devolve (login, senha) ou None se já tiver."""
    from alunos.models import Aluno

    e_aluno = isinstance(pessoa, Aluno)
    if Acesso.objects.filter(**({"aluno": pessoa} if e_aluno else {"monitor": pessoa})).exists():
        return None
    if e_aluno:
        base = f"al{pessoa.numero}"
    else:
        base = (pessoa.matricula or pessoa.nome_guerra).lower().replace(" ", "").replace(".", "").replace("-", "")
    login = _login_livre(base)
    senha = senha_provisoria()
    user = User.objects.create_user(login, password=senha, first_name=str(pessoa))
    user.groups.add(Group.objects.get(name=ALUNO if e_aluno else MONITOR))
    Acesso.objects.create(usuario=user, aluno=pessoa if e_aluno else None,
                          monitor=None if e_aluno else pessoa, deve_trocar_senha=True)
    registrar(quem_criou, f"Acesso criado: {pessoa} (usuário “{login}”)", "acesso")
    return login, senha


def nova_senha_provisoria(user, quem_fez=None):
    senha = senha_provisoria()
    user.set_password(senha)
    user.save()
    Acesso.objects.update_or_create(usuario=user, defaults={"deve_trocar_senha": True})
    registrar(quem_fez, f"Senha provisória gerada para “{user.username}”", "acesso")
    return senha
