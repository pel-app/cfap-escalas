"""App instalável (celular Android/iPhone e computador): manifesto, service worker e tela sem internet."""

from django.http import HttpResponse, JsonResponse
from django.shortcuts import render
from django.templatetags.static import static


def manifesto(request):
    return JsonResponse({
        "name": "Escalas CFAP",
        "short_name": "Escalas CFAP",
        "description": "Escala de expediente e serviço interno, monitores e material do CFAP.",
        "lang": "pt-BR",
        "start_url": "/",
        "scope": "/",
        "display": "standalone",
        "background_color": "#0b1f7e",
        "theme_color": "#0b1f7e",
        "icons": [
            {"src": static("app/icone-192.png"), "sizes": "192x192", "type": "image/png"},
            {"src": static("app/icone-512.png"), "sizes": "512x512", "type": "image/png"},
            {"src": static("app/icone-mascara-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }, content_type="application/manifest+json", json_dumps_params={"ensure_ascii": False})


def service_worker(request):
    from django.contrib.staticfiles import finders
    with open(finders.find("app/sw.js"), encoding="utf-8") as f:
        r = HttpResponse(f.read(), content_type="application/javascript")
    r["Service-Worker-Allowed"] = "/"
    r["Cache-Control"] = "no-cache"
    return r


def offline(request):
    return render(request, "core/offline.html")
