from pathlib import Path
import os

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent

# Carrega variáveis privadas do arquivo .env sem colocá-las no código-fonte.
load_dotenv(BASE_DIR / ".env")


SECRET_KEY = os.getenv("DJANGO_SECRET_KEY")

DEBUG = True

ALLOWED_HOSTS = ["*"]


# Application definition

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    'App',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'Codecop.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
            ],
        },
    },
]

WSGI_APPLICATION = 'Codecop.wsgi.application'


# Database

DATABASES = {
    'default': {
        'ENGINE': 'django.db.backends.sqlite3',
        'NAME': BASE_DIR / 'db.sqlite3',
    }
}

# Password validation

AUTH_PASSWORD_VALIDATORS = [
    {
        'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator',
    },
    {
        'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator',
    },
]


AUTH_USER_MODEL = "App.Usuario"
LOGIN_URL = "login"
LOGOUT_REDIRECT_URL = "login"


LANGUAGE_CODE = 'en-us'

TIME_ZONE = 'UTC'

USE_I18N = True

USE_TZ = True


STATIC_URL = 'static/'

# =====================================================
# ARQUIVOS ENVIADOS PELOS USUÁRIOS
# =====================================================

MEDIA_URL = '/media/'

MEDIA_ROOT = BASE_DIR / 'media'


DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'


# =====================================================
# E-MAIL / REDEFINIÇÃO DE SENHA
# =====================================================

EMAIL_BACKEND = os.getenv(
    "EMAIL_BACKEND",
    "django.core.mail.backends.console.EmailBackend",
)

EMAIL_HOST = os.getenv("EMAIL_HOST", "smtp.gmail.com")

EMAIL_PORT = int(
    os.getenv("EMAIL_PORT", "587")
)

EMAIL_USE_TLS = os.getenv(
    "EMAIL_USE_TLS",
    "True"
).lower() in {"1", "true", "yes", "sim"}

EMAIL_USE_SSL = os.getenv(
    "EMAIL_USE_SSL",
    "False"
).lower() in {"1", "true", "yes", "sim"}

EMAIL_HOST_USER = os.getenv(
    "EMAIL_HOST_USER",
    ""
)

EMAIL_HOST_PASSWORD = os.getenv(
    "EMAIL_HOST_PASSWORD",
    ""
)

DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL",
    EMAIL_HOST_USER or "CODECOP <no-reply@codecop.local>",
)
# =====================================================
# GEMINI / ANÁLISE VETORIAL DE CÓDIGO
# =====================================================

# Nunca escreva a chave diretamente neste arquivo.
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")

# Modelo de geração usado para nota, feedback e análise pedagógica.
# Pode ser trocado no .env sem alterar o código.
GEMINI_MODEL = os.getenv("GEMINI_MODEL", "gemini-3.8-flash")

# Modelo de embeddings usado para similaridade semântica.
GEMINI_EMBEDDING_MODEL = os.getenv(
    "GEMINI_EMBEDDING_MODEL",
    "gemini-embedding-001",
)
GEMINI_EMBEDDING_DIMENSIONS = int(
    os.getenv("GEMINI_EMBEDDING_DIMENSIONS", "768")
)

# Limites preventivos de tamanho/custo.
CODECOP_MAX_SOURCE_BYTES = int(os.getenv("CODECOP_MAX_SOURCE_BYTES", "300000"))
CODECOP_MAX_EMBED_CHARS = int(os.getenv("CODECOP_MAX_EMBED_CHARS", "50000"))
CODECOP_MAX_PROMPT_CODE_CHARS = int(
    os.getenv("CODECOP_MAX_PROMPT_CODE_CHARS", "30000")
)

# Limiares do projeto. Não são verdades universais; o professor pode calibrá-los.
CODECOP_PLAGIO_THRESHOLD = float(os.getenv("CODECOP_PLAGIO_THRESHOLD", "75"))
CODECOP_AI_SIGNAL_THRESHOLD = float(os.getenv("CODECOP_AI_SIGNAL_THRESHOLD", "85"))

