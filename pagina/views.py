"""A página verde rodando neste sistema, sem o claude.ai.

- /            → a página (precisa entrar com usuário e senha)
- /publico/    → versão pública, sem login (atualizada por “Marcar como publicada”)
- /pagina/api/ → onde a página lê e grava os dados (ver static/pagina/ponte.js)

O arquivo da página é o mesmo publicado no claude.ai: pagina-online/escala.html.
Ao entregar, trocamos os endereços de internet (bibliotecas e fontes) pelos guardados aqui,
para funcionar sem depender de serviço externo."""

import json
import re
from datetime import timedelta
from pathlib import Path

from django.conf import settings
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import Max
from django.http import HttpResponse, HttpResponseBadRequest, JsonResponse
from django.templatetags.static import static
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_GET, require_POST

from core.permissoes import pode

from .models import DocPagina, PublicoPagina, TravaPagina

ARQUIVO = Path(settings.BASE_DIR) / "pagina-online" / "escala.html"
COLECOES = {"cfap", "escalas"}
IDENT_OK = re.compile(r"^[A-Za-z0-9_.-]{1,80}$")
CDN = "https://cdnjs.cloudflare.com/ajax/libs/"
FONTES_GOOGLE = re.compile(r"https://fonts\.googleapis\.com/css2\?[^\"'\\\s]*")
LINK_DISPOSITIVOS = re.compile(r"https://(?:claude\.ai/(?:code/)?artifact/5EyGWpKFDfmeyor7mJid9o|cfapescalas\.pythonanywhere\.com/dispositivos/)")
BLOCO_PUBLICO = re.compile(r'(<script type="application/json" id="dados-publicos">)(.*?)(</script>)', re.S)
LIMITE_JSON = 20 * 1024 * 1024

_cache = {"mtime": None, "html": ""}


def pode_escrever(user):
    return pode(user, "escala_editar") or pode(user, "escala_gerar")


def _arquivo():
    m = ARQUIVO.stat().st_mtime
    if _cache["mtime"] != m:
        _cache["html"] = ARQUIVO.read_text(encoding="utf-8")
        _cache["mtime"] = m
    return _cache["html"]


def _local(request, html):
    """Troca bibliotecas, fontes e o link dos dispositivos pelos deste sistema."""
    html = html.replace(CDN, static("pagina/libs/"))
    html = FONTES_GOOGLE.sub(static("pagina/fontes.css"), html)
    html = LINK_DISPOSITIVOS.sub(request.build_absolute_uri(reverse("dispositivos")), html)
    return html


def _json_publico():
    pub = PublicoPagina.objects.order_by("-atualizado").first()
    if pub:
        m = BLOCO_PUBLICO.search(pub.html)
        if m:
            return m.group(2)
    return ""


@login_required
def pagina(request):
    html = _local(request, _arquivo())
    publico = _json_publico()
    html = BLOCO_PUBLICO.sub(lambda m: m.group(1) + publico + m.group(3), html, count=1)
    cfg = {
        "api": reverse("pagina_api_dados").rsplit("dados/", 1)[0],
        "entrar": reverse("login"),
        "podeEscrever": pode_escrever(request.user),
        "usuario": request.user.get_username(),
    }
    ponte = (
        f'<link rel="manifest" href="{reverse("manifesto")}"><meta name="theme-color" content="#0b1f7e">'
        f'<link rel="icon" href="{static("app/favicon-32.png")}"><link rel="apple-touch-icon" href="{static("app/apple-touch-icon.png")}">'
        f'<link rel="stylesheet" href="{static("pagina/tema-cfap.css")}">'
        f"<script>window.CFAP_PONTE={json.dumps(cfg)};</script>"
        f'<script src="{static("pagina/ponte.js")}"></script>\n'
    )
    html = html.replace('<div id="raiz"></div>', '<div id="raiz"></div>\n' + ponte, 1)
    resp = HttpResponse(html)
    resp["Cache-Control"] = "no-cache"
    from django.middleware.csrf import get_token
    get_token(request)  # garante o cookie csrftoken para a ponte gravar
    return resp


def publico(request):
    pub = PublicoPagina.objects.order_by("-atualizado").first()
    if not pub:
        return HttpResponse(
            "<!doctype html><meta charset=utf-8><meta name=viewport content='width=device-width'>"
            "<p style='font:18px system-ui;padding:24px'>Ainda não há escala publicada. "
            "Quem faz a escala toca em “Marcar como publicada” e este link passa a mostrar.</p>",
            status=404,
        )
    resp = HttpResponse(_local(request, pub.html))
    resp["Cache-Control"] = "no-cache"
    return resp


# ------------------------------- API da ponte -------------------------------

def _api_login(view):
    def envolvida(request, *a, **k):
        if not request.user.is_authenticated:
            return JsonResponse({"erro": "entre de novo"}, status=401)
        return view(request, *a, **k)
    envolvida.__name__ = view.__name__
    return envolvida


def _corpo(request):
    if len(request.body) > LIMITE_JSON:
        raise ValueError("arquivo grande demais")
    return json.loads(request.body.decode("utf-8") or "null")


def _gravar(col, ident, dados, user):
    """Grava um documento com a próxima versão. Chamar dentro de transaction.atomic()."""
    versao = (DocPagina.objects.aggregate(m=Max("versao"))["m"] or 0) + 1
    DocPagina.objects.update_or_create(
        col=col, ident=ident,
        defaults={"dados": dados, "apagado": dados is None, "versao": versao, "por": user},
    )
    return versao


@require_GET
@_api_login
def api_dados(request):
    try:
        desde = int(request.GET.get("desde", "0"))
    except ValueError:
        desde = 0
    qs = DocPagina.objects.filter(versao__gt=desde)
    if desde == 0:
        qs = qs.filter(apagado=False)
    docs = [{"col": d.col, "id": d.ident, "dados": d.dados, "apagado": d.apagado} for d in qs.order_by("versao")]
    versao = DocPagina.objects.aggregate(m=Max("versao"))["m"] or 0
    return JsonResponse({"versao": versao, "docs": docs})


@require_POST
@_api_login
def api_gravar(request):
    if not pode_escrever(request.user):
        return JsonResponse({"erro": "seu acesso é só de consulta"}, status=403)
    try:
        c = _corpo(request)
        col, ident, dados = c["col"], str(c["id"]), c.get("dados")
    except (ValueError, KeyError, TypeError):
        return HttpResponseBadRequest("dados inválidos")
    if col not in COLECOES or not IDENT_OK.match(ident):
        return HttpResponseBadRequest("documento inválido")
    with transaction.atomic():
        versao = _gravar(col, ident, dados, request.user)
    return JsonResponse({"ok": True, "versao": versao})


@require_POST
@_api_login
def api_trava(request):
    if not pode_escrever(request.user):
        return JsonResponse({"acquired": False})
    try:
        c = _corpo(request)
        chave = str(c["chave"])[:120]
        ttl = min(max(int(c.get("ttl_ms", 30000)), 1000), 300000)
    except (ValueError, KeyError, TypeError):
        return HttpResponseBadRequest("dados inválidos")
    agora = timezone.now()
    with transaction.atomic():
        t, novo = TravaPagina.objects.select_for_update().get_or_create(chave=chave, defaults={"ate": agora + timedelta(milliseconds=ttl)})
        if not novo:
            if t.ate > agora:
                return JsonResponse({"acquired": False})
            t.ate = agora + timedelta(milliseconds=ttl)
            t.save()
    return JsonResponse({"acquired": True})


@require_POST
@_api_login
def api_publicar(request):
    if not pode_escrever(request.user):
        return JsonResponse({"erro": "seu acesso é só de consulta"}, status=403)
    try:
        html = str(_corpo(request)["html"])
    except (ValueError, KeyError, TypeError):
        return HttpResponseBadRequest("dados inválidos")
    if not BLOCO_PUBLICO.search(html):
        return HttpResponseBadRequest("página pública inválida")
    PublicoPagina.objects.all().delete()
    PublicoPagina.objects.create(html=html)
    return JsonResponse({"ok": True})


@require_POST
@_api_login
def api_importar(request):
    """Traz a cópia baixada na página antiga (Ajustes › Baixar cópia dos dados).
    Não apaga nada que já esteja aqui: grava por cima só o que vem no arquivo."""
    if not pode_escrever(request.user):
        return JsonResponse({"erro": "seu acesso é só de consulta"}, status=403)
    try:
        c = _corpo(request)
        if not isinstance(c, dict) or c.get("formato") != "cfap-escalas-pagina":
            raise ValueError
    except ValueError:
        return JsonResponse({"erro": "não é uma cópia da página"}, status=400)
    alunos = [[a[0], a[1], 0 if (len(a) > 2 and a[2] == 0) else 1] for a in (c.get("alunos") or [])]
    escalas = c.get("escalas") or {}
    with transaction.atomic():
        if c.get("config"):
            _gravar("cfap", "config", c["config"], request.user)
        if c.get("brasoes"):
            _gravar("cfap", "brasoes", c["brasoes"], request.user)
        _gravar("cfap", "impedimentos", {"lista": c.get("impedimentos") or []}, request.user)
        _gravar("cfap", "alunos", {"lista": alunos}, request.user)
        for data, esc in escalas.items():
            if IDENT_OK.match(str(data)) and isinstance(esc, dict):
                _gravar("escalas", str(data), esc, request.user)
    return JsonResponse({"ok": True, "alunos": len(alunos), "escalas": len(escalas)})


@require_POST
@_api_login
def api_conferir(request):
    """Troca o documento que o CONFERIR do PDF abre (/dispositivos/). Sem arquivo: volta ao padrão."""
    if not pode_escrever(request.user):
        return JsonResponse({"erro": "seu acesso é só de consulta"}, status=403)
    from core.models import Configuracao

    cfg = Configuracao.atual()
    arq = request.FILES.get("arquivo")
    if arq is None:
        if cfg.disp_pdf:
            cfg.disp_pdf.delete(save=False)
        cfg.disp_pdf = ""
        cfg.save()
        return JsonResponse({"ok": True, "padrao": True})
    if arq.size > 15 * 1024 * 1024:
        return JsonResponse({"erro": "PDF grande demais (máximo 15 MB)"}, status=400)
    if arq.read(5) != b"%PDF-":
        return JsonResponse({"erro": "o arquivo não é um PDF"}, status=400)
    arq.seek(0)
    if cfg.disp_pdf:
        cfg.disp_pdf.delete(save=False)
    cfg.disp_pdf.save(arq.name, arq, save=True)
    return JsonResponse({"ok": True, "nome": arq.name})
