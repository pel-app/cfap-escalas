"""Sistema dos Xerifes (TESTE): uma tela separada, no próprio site, que faz o papel do sistema do CFAP onde
os xerifes mandam as alterações dos alunos. Aqui só se SOBE O DOCUMENTO (PDF, Word, planilha ou texto) com as
alterações do dia; a tela lê, mostra para conferir e grava pelo MESMO caminho do sistema real
(sistema_cfap.aplicar, origem "sistema"). O que for confirmado aparece sozinho na escala: na página (aba
Alterações) e no sistema completo /escala/ (impedimentos dos alunos, ligados pelo id).

Endereço: /sistema-cfap-teste/ (precisa entrar com usuário e senha do site). Quando o sistema real do CFAP
estiver ligado (CFAP_SISTEMA_LIGADO=1), esta tela some (404)."""

import io
from datetime import date

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import Http404
from django.shortcuts import redirect, render
from django.utils import timezone

from alunos.alteracoes import ler_lista
from core.importacao import extrair_texto

from .models import DocPagina
from .sistema_cfap import _converter, aplicar
from .views import pode_escrever

PREFIXO = "teste-"
LIMITE_ARQUIVO = 10 * 1024 * 1024
# tipos lidos (alunos.alteracoes) → nomes da página
TIPO_PAGINA = {"dispensa_medica": "DM", "fora_cfap": "Fora do CFAP", "licenca": "Licença", "ferias": "Férias",
               "missao": "Missão", "baixa": "Baixa hospitalar", "luto": "Luto / núpcias", "outro": "Outro"}
TIPOS = ["DM", "Fora do CFAP", "Licença", "Férias", "Missão", "Baixa hospitalar", "Luto / núpcias", "Outro"]


class _Aluno:
    def __init__(self, nome):
        self.nome_guerra = nome


def _alunos():
    """Alunos da página e do sistema completo (/escala/)."""
    from alunos.models import Aluno

    doc = DocPagina.objects.filter(col="cfap", ident="alunos").first()
    lista = (doc.dados or {}).get("lista", []) if doc and doc.dados else []
    out = {a.numero: a.nome_guerra for a in Aluno.objects.filter(ativo=True)}
    out.update({int(x[0]): str(x[1]) for x in lista
                if x and len(x) >= 2 and str(x[0]).isdigit() and (len(x) < 3 or x[2] != 0)})
    return out


def _registradas():
    doc = DocPagina.objects.filter(col="cfap", ident="impedimentos").first()
    lista = (doc.dados or {}).get("lista", []) if doc and doc.dados else []
    return [i for i in lista if i.get("origem") == "sistema"]


def _texto_do_arquivo(arquivo):
    nome = (arquivo.name or "").lower()
    if nome.endswith((".xlsx", ".xlsm")):
        from openpyxl import load_workbook

        wb = load_workbook(io.BytesIO(arquivo.read()), read_only=True, data_only=True)
        linhas = []
        for ws in wb.worksheets:
            for row in ws.iter_rows(values_only=True):
                cel = [c.strftime("%d/%m/%Y") if hasattr(c, "strftime") else str(c) for c in row if c not in (None, "")]
                if cel:
                    linhas.append(" ".join(cel))
        return "\n".join(linhas)
    return extrair_texto(arquivo)


def _br(iso):
    a, m, d = iso.split("-")
    return f"{d}/{m}"


def ler_documento(arq, data_txt=""):
    """Lê o documento e devolve (prévia, erro). Usado pela tela e pelo app Xerifes (GitHub)."""
    if not arq:
        return None, "Escolha o documento com as alterações."
    if arq.size > LIMITE_ARQUIVO:
        return None, "Documento grande demais (até 10 MB)."
    try:
        base = date.fromisoformat(data_txt or timezone.localdate().isoformat())
    except ValueError:
        base = timezone.localdate()
    try:
        texto = _texto_do_arquivo(arq)
    except Exception as e:  # documento que não abre
        return None, f"Não consegui ler “{arq.name}”: {e}"
    alunos = _alunos()
    previa = []
    for x in ler_lista(texto, base, {n: _Aluno(nm) for n, nm in alunos.items()}):
        if x.get("numero") is None:
            continue  # cabeçalhos, assinaturas e linhas sem número de aluno
        previa.append({"n": x["numero"], "nome": alunos.get(x["numero"], ""), "tipo": TIPO_PAGINA.get(x["tipo"], "Outro"),
                       "det": x.get("detalhe", ""), "ini": x["inicio"].isoformat(), "fim": x["fim"].isoformat(),
                       "ok": not x.get("erro"), "erro": x.get("erro", ""), "linha": x["linha"][:160]})
    if not previa:
        return None, f"Não encontrei alterações em “{arq.name}”. Cada linha precisa ter o número do aluno."
    return {"arquivo": arq.name[:120], "data": base.isoformat(), "itens": previa}, ""


def enviar(arquivo, escolhidos):
    """escolhidos: [{n, tipo, ini, fim, det}] já conferidos → grava (página e /escala/). Devolve (quantas, sem_aluno)."""
    alunos, itens, carimbo = _alunos(), [], timezone.now().strftime("%Y%m%d%H%M%S%f")
    for k, x in enumerate(escolhidos):
        try:
            n = int(x.get("n"))
        except (TypeError, ValueError):
            continue
        if n not in alunos:
            continue
        ini = str(x.get("ini") or "")[:10]
        fim = max(ini, str(x.get("fim") or ini)[:10])
        tipo = x.get("tipo") if x.get("tipo") in TIPOS else "Outro"
        itens.append(_converter({"id": f"{PREFIXO}{carimbo}-{k}", "numero": n, "tipo": tipo, "inicio": ini, "fim": fim,
                                 "detalhe": str(x.get("det") or "")[:200],
                                 "registrado_por": f"Xerifes (teste) · {str(arquivo)[:60]}"}))
    if not itens:
        return 0, []
    return len(itens), aplicar(itens).get("sem_aluno", [])


def apagar(ident=None, todas=False):
    ids = [i["id"] for i in _registradas() if str(i.get("id", "")).startswith("sis-" + PREFIXO)]
    if not todas:
        ids = [i for i in ids if i == ident]
    if ids:
        aplicar([(i, None) for i in ids])
    return len(ids)


def enviadas():
    alunos = _alunos()
    lista = sorted(_registradas(), key=lambda i: (i.get("ini", ""), i.get("n", 0)), reverse=True)
    for i in lista:
        i["nome"] = alunos.get(i.get("n"), "")
        i["ini_br"], i["fim_br"] = _br(i["ini"]), _br(i["fim"])
    return lista


def _ler(request):
    previa, erro = ler_documento(request.FILES.get("arquivo"), request.POST.get("data"))
    if erro:
        messages.error(request, erro)
    else:
        request.session["xer_previa"] = previa


def _registrar(request):
    p = request.session.pop("xer_previa", None)
    if not p:
        return
    escolhidos = [{"n": x["n"], "tipo": request.POST.get(f"t{k}") or x["tipo"], "ini": request.POST.get(f"i{k}") or x["ini"],
                   "fim": request.POST.get(f"f{k}") or x["fim"], "det": request.POST.get(f"d{k}", x["det"])}
                  for k, x in enumerate(p["itens"]) if request.POST.get(f"m{k}")]
    n, sem_aluno = enviar(p["arquivo"], escolhidos)
    if not n:
        messages.error(request, "Nenhuma alteração marcada.")
        return
    messages.success(request, f"{n} alteração(ões) enviada(s). Já estão na escala (página e /escala/).")
    if sem_aluno:
        messages.error(request, "Não cadastrados na escala completa (/escala/), ficaram só na página: AL "
                       + ", ".join(map(str, sem_aluno)) + ". Cadastre esses alunos lá.")


@login_required
def tela(request):
    if getattr(settings, "CFAP_SISTEMA_LIGADO", False):
        raise Http404("o sistema real do CFAP já está ligado")
    pode = pode_escrever(request.user)
    if request.method == "POST":
        if not pode:
            messages.error(request, "Seu usuário não pode enviar alterações.")
            return redirect("sistema_teste")
        acao = request.POST.get("acao")
        if acao == "ler":
            _ler(request)
        elif acao == "registrar":
            _registrar(request)
        elif acao == "cancelar":
            request.session.pop("xer_previa", None)
        elif acao == "apagar":
            aplicar([(str(request.POST.get("id", "")), None)])
            messages.success(request, "Apagada; saiu também da escala.")
        elif acao == "apagar-todas":
            n = apagar(todas=True)
            messages.success(request, f"{n} alteração(ões) de teste apagada(s); saíram também da escala.")
        return redirect("sistema_teste")
    previa = request.session.get("xer_previa")
    if previa:
        for x in previa["itens"]:
            x["ini_br"], x["fim_br"] = _br(x["ini"]), _br(x["fim"])
    lista = enviadas()
    from .xerifes_api import APP_URL, sql_supabase
    return render(request, "pagina/sistema_teste.html", {
        "tipos": TIPOS, "hoje": timezone.localdate().isoformat(), "lista": lista, "previa": previa, "pode": pode,
        "app_url": APP_URL, "sql_supabase": sql_supabase(request) if pode else "",
        "n_ok": sum(1 for x in (previa or {}).get("itens", []) if x["ok"]),
    })
