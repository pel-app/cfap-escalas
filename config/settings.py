"""
Configurações do Sistema de Escalas do CFAP.

Valores sensíveis (chave secreta, modo debug, endereços permitidos) vêm de
variáveis de ambiente. Para desenvolvimento local nada precisa ser definido.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

# No servidor online, as configurações ficam no arquivo .env (fora do GitHub), criado
# por preparar_servidor.py: uma por linha, NOME=valor. O que já estiver no ambiente vale mais.
_env = BASE_DIR / ".env"
if _env.exists():
    for _linha in _env.read_text(encoding="utf-8").splitlines():
        if "=" in _linha and not _linha.lstrip().startswith("#"):
            _k, _v = _linha.split("=", 1)
            os.environ.setdefault(_k.strip(), _v.strip())

# --- Segurança -------------------------------------------------------------
# Em produção, defina CFAP_SECRET_KEY com um valor longo e aleatório.
SECRET_KEY = os.environ.get(
    "CFAP_SECRET_KEY",
    "dev-apenas-local-troque-em-producao",
)
DEBUG = os.environ.get("CFAP_DEBUG", "1") == "1"
ALLOWED_HOSTS = [
    h.strip()
    for h in os.environ.get("CFAP_ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if h.strip()
]

# Endereço público (ex.: https://cfap.pythonanywhere.com) — necessário para os formulários no servidor online.
CSRF_TRUSTED_ORIGINS = [
    o.strip() for o in os.environ.get("CFAP_ORIGENS", "").split(",") if o.strip()
]
if not DEBUG:
    # online (https): cookies só por conexão segura
    SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.environ.get("CFAP_HTTPS", "1") == "1"
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = SESSION_COOKIE_SECURE

# --- Aplicações ------------------------------------------------------------
INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    # Módulos do sistema
    "core",        # configurações gerais, painel do dia, registro de alterações
    "monitores",   # monitores, grades A/B e presença
    "alunos",      # alunos e impedimentos (dispensa médica, licença...)
    "escalas",     # funções e escala de serviço dos alunos
    "materiais",   # inventário e cautela de material
    "acessos",     # vínculo usuário↔pessoa, delegações, troca de senha
    "pagina",      # a página verde (escala) rodando aqui, sem o claude.ai
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "acessos.middleware.TrocaDeSenhaObrigatoria",
    "core.copias.CopiaDoDia",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "core.permissoes.contexto",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# --- Banco de dados --------------------------------------------------------
# SQLite para desenvolvimento. Para produção, troque por PostgreSQL
# (veja o README).
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        # CFAP_DB_PATH: onde fica o arquivo do banco (no servidor online, fora da pasta do código)
        "NAME": os.environ.get("CFAP_DB_PATH") or BASE_DIR / "db.sqlite3",
        # várias telas abertas gravando ao mesmo tempo: espera a vez em vez de dar erro
        "OPTIONS": {"timeout": 20, "transaction_mode": "IMMEDIATE"},
    }
}

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# --- Login -----------------------------------------------------------------
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "pagina"
LOGOUT_REDIRECT_URL = "login"

# A sessão expira após 12 horas e ao fechar o navegador (computadores compartilhados).
# No celular (app na tela inicial) dá para manter conectado por mais dias: CFAP_SESSAO_DIAS=30.
_dias = int(os.environ.get("CFAP_SESSAO_DIAS", "0") or 0)
SESSION_COOKIE_AGE = _dias * 24 * 60 * 60 if _dias else 12 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = not _dias

# Ligação com o sistema do CFAP (de lá vêm as alterações dos alunos; ver LIGAR-SISTEMA-CFAP.md).
# CFAP_CHAVE_SISTEMA: chave secreta que o sistema do CFAP usa para mandar as alterações para cá.
CFAP_CHAVE_SISTEMA = os.environ.get("CFAP_CHAVE_SISTEMA", "").strip()
# Ligado = o lançamento à mão some da tela de Alterações (tudo vem do sistema do CFAP).
# App Xerifes (teste) no GitHub Pages: de onde ele pode chamar este site e o endereço dele.
CFAP_XERIFES_ORIGENS = os.environ.get("CFAP_XERIFES_ORIGENS", "https://pel-app.github.io")
CFAP_XERIFES_URL = os.environ.get("CFAP_XERIFES_URL", "https://pel-app.github.io/cfap-escalas/xerifes/")
CFAP_SISTEMA_LIGADO = os.environ.get("CFAP_SISTEMA_LIGADO", "1" if CFAP_CHAVE_SISTEMA else "0") == "1"

# --- Idioma e fuso ---------------------------------------------------------
LANGUAGE_CODE = "pt-br"
TIME_ZONE = "America/Sao_Paulo"
USE_I18N = True
USE_TZ = True

# --- Arquivos estáticos (CSS) ----------------------------------------------
STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
STATIC_ROOT = BASE_DIR / "staticfiles"

# --- Arquivos enviados (brasões) --------------------------------------------
MEDIA_URL = "arquivos/"
MEDIA_ROOT = Path(os.environ["CFAP_ARQUIVOS"]) if os.environ.get("CFAP_ARQUIVOS") else BASE_DIR / "arquivos"
# onde ficam as cópias de segurança diárias do banco (padrão: pasta "copias" ao lado do banco)
CFAP_COPIAS = os.environ.get("CFAP_COPIAS", "")
# Limite de envio (documentos com a relação de alunos)
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
