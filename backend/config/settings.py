import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
# Set DJANGO_SECRET_KEY and DJANGO_DEBUG=0 if you ever deploy.
SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "local-dev-only-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "1") == "1"
ALLOWED_HOSTS = ["localhost", "127.0.0.1"]
INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "rest_framework", "corsheaders", "jobs",
]
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates", "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages"]},
}]
DATABASES = {"default": {"ENGINE": "django.db.backends.sqlite3", "NAME": BASE_DIR / "db.sqlite3"}}
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
TIME_ZONE = "Asia/Kolkata"
USE_TZ = True
CORS_ALLOWED_ORIGINS = ["http://localhost:5173", "http://127.0.0.1:5173"]
REST_FRAMEWORK = {
    "DEFAULT_PAGINATION_CLASS": "rest_framework.pagination.PageNumberPagination",
    "PAGE_SIZE": 10,
}

# --- production and collection settings ---
import dj_database_url
from django.core.exceptions import ImproperlyConfigured


def env_list(name, default):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


DEBUG = os.environ.get("DJANGO_DEBUG", "True").lower() in ("1", "true")
if not DEBUG and SECRET_KEY == "local-dev-only-key":
    raise ImproperlyConfigured("Set DJANGO_SECRET_KEY")
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173")
if os.environ.get("DATABASE_URL"):
    DATABASES = {"default": dj_database_url.parse(os.environ["DATABASE_URL"], conn_max_age=60)}
STATIC_ROOT = BASE_DIR / "staticfiles"
MIDDLEWARE.insert(2, "whitenoise.middleware.WhiteNoiseMiddleware")
if not DEBUG:
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SECURE_SSL_REDIRECT = SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = True

JOB_PROVIDER_ENABLED = os.environ.get("JOB_PROVIDER_ENABLED", "False").lower() in ("1", "true")
JOB_MAX_PAGES = int(os.environ.get("JOB_MAX_PAGES", "3"))
JOB_QUERIES = [((q.split("|") + [""])[:2] if q != "*" else ["", ""]) for q in os.environ.get(
    "JOB_QUERIES", "*;python;java;full stack;data analyst;software engineer;react;node;javascript;sql;aws;devops"
).split(";") if q]
PAGE_SIZE_DEFAULT = int(os.environ.get("PAGE_SIZE", "10"))
PAGE_SIZE_MAX = 50
REST_FRAMEWORK = {"DEFAULT_PAGINATION_CLASS": "jobs.pagination.Pages"}
