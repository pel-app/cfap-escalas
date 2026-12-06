"""Sistema do CFAP (TESTE): uma tela separada, no próprio site, que faz o papel do sistema onde os xerifes
registram as alterações. Ela grava pelo MESMO caminho do sistema real (sistema_cfap.aplicar, origem "sistema"),
então o que for registrado aqui aparece sozinho na escala (aba Alterações), sem arquivo e sem chave.

Endereço: /sistema-cfap-teste/ (precisa entrar com usuário e senha do site). Quando o sistema real do CFAP
estiver ligado (CFAP_SISTEMA_LIGADO=1), esta tela some (404)."""

import re
from datetime import date, timedelta

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone

from .models import DocPagina
from .sistema_cfap import TIPOS, _converter, aplicar
from .views import pode_escrever

PREFIXO = "teste-"


def _alunos():
    doc = DocPagina.objects.filter(col="cfap", ident="alunos").first()
    lista = (doc.dados or {}).get("lista", []) if doc and doc.dados else []
    return {int(x[0]): str(x[1]) for x in lista if x and len(x) >= 2 and str(x[0]).isdigit() and (len(x) < 3 or x[2] != 0)}


def _registradas():
    doc = DocPagina.objects.filter(col="cfap", ident="impedimentos").first()
    lista = (doc.dados or {}).get("lista", []) if doc and doc.dados else []
    return [i for i in lista if i.get("origem") == "sistema"]


@login_required
def tela(request):
    if getattr(settings, "CFAP_SISTEMA_LIGADO", False):
        raise Http404("o sistema real do CFAP já está ligado")
    alunos = _alunos()
    if request.method == "POST":
        if not pode_escrever(request.user):
            messages.error(request, "Seu usuário não pode registrar alterações.")
            return redirect("sistema_teste")
        acao = request.POST.get("acao")
        if acao == "apagar":
            ident = str(request.POST.get("id", ""))
            aplicar([(ident, None)])
            messages.success(request, "Apagada no sistema do CFAP; saiu também da escala.")
            return redirect("sistema_teste")
        num = re.sub(r"\D", "", request.POST.get("numero", ""))
        por = request.POST.get("por", "").strip()[:80]
        request.session["sis_teste_por"] = por
        if not num or int(num) not in alunos:
            messages.error(request, "Informe o número de um aluno cadastrado na escala.")
            return redirect("sistema_teste")
        try:
            ini = date.fromisoformat(request.POST.get("inicio", ""))
            dias = max(1, min(365, int(request.POST.get("dias") or 1)))
            fim_txt = request.POST.get("fim", "")
            fim = date.fromisoformat(fim_txt) if fim_txt else ini + timedelta(days=dias - 1)
            item = _converter({"id": PREFIXO + timezone.now().strftime("%Y%m%d%H%M%S%f"), "numero": num,
                               "tipo": request.POST.get("tipo", ""), "inicio": ini.isoformat(), "fim": fim.isoformat(),
                               "detalhe": request.POST.get("detalhe", ""), "registrado_por": por})
        except ValueError as e:
            messages.error(request, f"Confira as datas: {e}.")
            return redirect("sistema_teste")
        aplicar([item])
        messages.success(request, f"Registrado. Já está na escala: AL {num} {alunos[int(num)]} fora de "
                                  f"{ini:%d/%m} a {fim:%d/%m}.")
        return redirect("sistema_teste")
    hoje = timezone.localdate()
    lista = sorted(_registradas(), key=lambda i: i.get("ini", ""), reverse=True)
    for i in lista:
        i["nome"] = alunos.get(i.get("n"), "")
        i["ini_br"] = "/".join(reversed(i["ini"].split("-")))[:5]
        i["fim_br"] = "/".join(reversed(i["fim"].split("-")))[:5]
    return render(request, "pagina/sistema_teste.html", {
        "tipos": [t for t, _ in TIPOS] + ["Outro"], "hoje": hoje.isoformat(), "lista": lista,
        "por": request.session.get("sis_teste_por", ""), "pode": pode_escrever(request.user),
    })
