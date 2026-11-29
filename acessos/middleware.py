from django.shortcuts import redirect
from django.urls import resolve

LIVRES = {"trocar_senha", "logout", "login"}


class TrocaDeSenhaObrigatoria:
    """Quem está com senha provisória só consegue usar o sistema depois de trocá-la."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and hasattr(user, "acesso") and user.acesso.deve_trocar_senha:
            try:
                nome = resolve(request.path_info).url_name
            except Exception:
                nome = None
            if nome not in LIVRES and not request.path_info.startswith("/static/"):
                return redirect("trocar_senha")
        return self.get_response(request)
