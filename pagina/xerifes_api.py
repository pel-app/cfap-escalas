"""Ligação do app Xerifes (teste) que fica no GitHub Pages — outro endereço, por isso é um app separado
do app CFAP no celular. O app manda o documento para cá ler, mostra para conferir e envia o que foi
marcado, pelo mesmo caminho da tela /sistema-cfap-teste/ (página e /escala/).

    GET  /api/xerifes-teste/          → confere a ligação e devolve as enviadas
    POST /api/xerifes-teste/ler/      → documento (campo "arquivo") + "data" → prévia
    POST /api/xerifes-teste/enviar/   → {"arquivo": "...", "itens": [{n, tipo, ini, fim, det}]}
    POST /api/xerifes-teste/apagar/   → {"id": "..."} ou {"todas": true}

A chave é criada sozinha e guardada no banco (ChaveXerifes); o app a recebe pelo botão
“Abrir o app Xerifes” da tela /sistema-cfap-teste/ (usuário com login). Só mexe nas alterações de
teste. Some (404) quando o sistema real do CFAP estiver ligado."""

import base64
import hmac
import json
import secrets

from django.conf import settings
from django.http import Http404, HttpResponse, JsonResponse
from django.views.decorators.csrf import csrf_exempt

from . import sistema_teste as st
from .models import ChaveXerifes

ORIGENS = [o.strip().rstrip("/") for o in
           (getattr(settings, "CFAP_XERIFES_ORIGENS", "") or "https://pel-app.github.io").split(",") if o.strip()]
APP_URL = getattr(settings, "CFAP_XERIFES_URL", "") or "https://pel-app.github.io/cfap-escalas/xerifes/"


def chave():
    c = ChaveXerifes.objects.order_by("pk").first()
    return (c or ChaveXerifes.objects.create(chave=secrets.token_urlsafe(32))).chave


def link_app(request):
    """Endereço do app com a ligação (site + chave) depois do #: o # não vai para o GitHub."""
    site = request.build_absolute_uri("/").rstrip("/")
    cod = base64.urlsafe_b64encode(f"{site}|{chave()}".encode()).decode().rstrip("=")
    return f"{APP_URL}#ligar={cod}"


def _cors(request, r):
    origem = (request.headers.get("Origin") or "").rstrip("/")
    if origem in ORIGENS:
        r["Access-Control-Allow-Origin"] = origem
        r["Access-Control-Allow-Headers"] = "Authorization, Content-Type"
        r["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
        r["Access-Control-Max-Age"] = "3600"
        r["Vary"] = "Origin"
    return r


def _api(fn):
    @csrf_exempt
    def view(request):
        if getattr(settings, "CFAP_SISTEMA_LIGADO", False):
            raise Http404("o sistema real do CFAP já está ligado")
        if request.method == "OPTIONS":
            return _cors(request, HttpResponse(status=204))
        rec = request.headers.get("Authorization", "")
        rec = rec[7:].strip() if rec.lower().startswith("bearer ") else ""
        if not rec or not hmac.compare_digest(rec.encode(), chave().encode()):
            return _cors(request, JsonResponse({"erro": "Ligação inválida. Abra o app de novo pelo site do CFAP."}, status=401))
        try:
            r = fn(request)
        except (ValueError, TypeError, KeyError) as e:
            r = JsonResponse({"erro": f"dados inválidos: {e}"}, status=400)
        return _cors(request, r)
    return view


def _lista():
    return [{k: i.get(k) for k in ("id", "n", "nome", "tipo", "det", "ini", "fim", "ini_br", "fim_br", "por")}
            for i in st.enviadas() if str(i.get("id", "")).startswith("sis-" + st.PREFIXO)]


@_api
def estado(request):
    return JsonResponse({"ok": True, "tipos": st.TIPOS, "enviadas": _lista()})


@_api
def ler(request):
    if request.method != "POST":
        return JsonResponse({"erro": "use POST"}, status=405)
    previa, erro = st.ler_documento(request.FILES.get("arquivo"), request.POST.get("data"))
    return JsonResponse({"erro": erro}, status=400) if erro else JsonResponse({"ok": True, **previa})


def _corpo(request):
    if request.method != "POST":
        raise ValueError("use POST")
    if len(request.body) > 2 * 1024 * 1024:
        raise ValueError("dados grandes demais")
    corpo = json.loads(request.body.decode("utf-8") or "{}")
    if not isinstance(corpo, dict):
        raise ValueError("esperado um objeto")
    return corpo


@_api
def enviar(request):
    corpo = _corpo(request)
    itens = corpo.get("itens") or []
    if not isinstance(itens, list):
        raise ValueError("itens deve ser uma lista")
    n, sem_aluno = st.enviar(corpo.get("arquivo") or "app", [x for x in itens if isinstance(x, dict)])
    return JsonResponse({"ok": True, "enviadas": n, "sem_aluno": sem_aluno, "lista": _lista()})


@_api
def apagar(request):
    corpo = _corpo(request)
    n = st.apagar(str(corpo.get("id") or ""), bool(corpo.get("todas")))
    return JsonResponse({"ok": True, "apagadas": n, "lista": _lista()})
