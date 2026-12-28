"""Configuração PostgreSQL para Docker/servidor. SQLite fica para testes rápidos."""
import os

from .settings import *  # noqa: F403
from .security import validate_production

# Nunca usar a chave histórica de settings.py em um ambiente conectado.
SECRET_KEY = os.environ["DJANGO_SECRET_KEY"]
DEBUG = os.environ.get("DJANGO_DEBUG", "0") == "1"
ALLOWED_HOSTS = [host.strip() for host in os.environ.get(
    "DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1"
).split(",") if host.strip()]
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": os.environ["POSTGRES_DB"],
        "USER": os.environ["POSTGRES_USER"],
        "PASSWORD": os.environ["POSTGRES_PASSWORD"],
        "HOST": os.environ.get("POSTGRES_HOST", "db"),
        "PORT": os.environ.get("POSTGRES_PORT", "5432"),
        "OPTIONS": {"sslmode": os.environ.get("POSTGRES_SSLMODE", "prefer" if DEBUG else "verify-full")},
    }
}
STATIC_ROOT = BASE_DIR / "staticfiles"  # noqa: F405
if not DEBUG:
    validate_production(SECRET_KEY, ALLOWED_HOSTS, DATABASES["default"]["PASSWORD"],
                        DATABASES["default"]["OPTIONS"]["sslmode"])
    if os.environ.get("POSTGRES_SSLROOTCERT"):
        DATABASES["default"]["OPTIONS"]["sslrootcert"] = os.environ["POSTGRES_SSLROOTCERT"]
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 3600
    # Configure somente quando o proxy confiável remover cabeçalhos enviados pelo cliente.
    if os.environ.get("DJANGO_TRUST_PROXY") == "1":
        SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
