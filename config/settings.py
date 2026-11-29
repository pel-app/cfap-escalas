"""
Configurações do Sistema de Escalas do CFAP.

Valores sensíveis (chave secreta, modo debug, endereços permitidos) vêm de
variáveis de ambiente. Para desenvolvimento local nada precisa ser definido.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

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
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "acessos.middleware.TrocaDeSenhaObrigatoria",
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
        "NAME": BASE_DIR / "db.sqlite3",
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
LOGIN_REDIRECT_URL = "painel"
LOGOUT_REDIRECT_URL = "login"

# A sessão expira após 12 horas e ao fechar o navegador (computadores compartilhados).
SESSION_COOKIE_AGE = 12 * 60 * 60
SESSION_EXPIRE_AT_BROWSER_CLOSE = True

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
MEDIA_ROOT = BASE_DIR / "arquivos"
# Limite de envio (documentos com a relação de alunos)
DATA_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024
FILE_UPLOAD_MAX_MEMORY_SIZE = 20 * 1024 * 1024

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
