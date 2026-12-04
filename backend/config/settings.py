"""PROOF API settings. Everything deploy-specific comes from environment variables (see .env.example)."""
import os
import sys
from pathlib import Path

from corsheaders.defaults import default_headers

BASE_DIR = Path(__file__).resolve().parent.parent

# Local secrets (git-ignored): the repo's .env, then backend/.env. Real environment variables win.
# Not under `manage.py test`: tests use fakes and must never spend a real key's quota.
for _env in (BASE_DIR.parent / ".env", BASE_DIR / ".env"):
    if _env.is_file() and "test" not in sys.argv:
        for _line in _env.read_text(encoding="utf-8").splitlines():
            _k, _sep, _v = _line.partition("=")
            if _sep and _k.strip() and not _k.strip().startswith("#"):
                os.environ.setdefault(_k.strip(), _v.strip())


def env_list(name, default=""):
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


SECRET_KEY = os.environ.get("DJANGO_SECRET_KEY", "dev-only-insecure-key")
DEBUG = os.environ.get("DJANGO_DEBUG", "true").lower() == "true"
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1")
# Render gives every service its public hostname: accept it even if DJANGO_ALLOWED_HOSTS forgot it.
if os.environ.get("RENDER_EXTERNAL_HOSTNAME"):
    ALLOWED_HOSTS.append(os.environ["RENDER_EXTERNAL_HOSTNAME"])

INSTALLED_APPS = [
    "django.contrib.contenttypes",
    "django.contrib.auth",
    "rest_framework",
    "corsheaders",
    "proof",
]

MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",
    "django.middleware.security.SecurityMiddleware",
    "django.middleware.common.CommonMiddleware",
]

ROOT_URLCONF = "config.urls"
WSGI_APPLICATION = "config.wsgi.application"

DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": os.environ.get("SQLITE_PATH", BASE_DIR / "db.sqlite3"),
    }
}

# The UI lives on another origin (Vite dev server / Vercel / Netlify).
CORS_ALLOWED_ORIGINS = env_list("CORS_ALLOWED_ORIGINS", "http://localhost:5173")
# The page is deployed on Netlify (see frontend/prototype/js/api.js): accept its https sites too.
CORS_ALLOWED_ORIGIN_REGEXES = [r"^https://[a-z0-9-]+(--[a-z0-9-]+)?\.netlify\.app$"]
# Locally the page may be opened from a file (origin "null") or any dev port. Production uses the list above.
CORS_ALLOW_ALL_ORIGINS = DEBUG
CORS_ALLOW_HEADERS = (*default_headers, "x-proof-visitor")  # the page's per-visit id (Vera's rate limit)

# Vera's answers and her daily AI budget must survive a restart or a redeploy, and be shared by all
# workers: a file cache (git-ignored). Tests get their own memory cache.
CACHES = {"default": (
    {"BACKEND": "django.core.cache.backends.locmem.LocMemCache"} if "test" in sys.argv else
    {"BACKEND": "django.core.cache.backends.filebased.FileBasedCache",
     "LOCATION": os.environ.get("CACHE_DIR", str(BASE_DIR / ".cache")), "OPTIONS": {"MAX_ENTRIES": 5000}})}

# No login in this app: no session auth means no CSRF on POST from the UI.
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": [],
    "UNAUTHENTICATED_USER": None,
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    # Vera uses free AI and search quotas: cap questions per visit (the daily AI budget is VERA_DAILY_CALLS).
    "DEFAULT_THROTTLE_RATES": {"vera": os.environ.get("VERA_RATE", "30/hour")},
}

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = False
USE_TZ = True
STATIC_URL = "static/"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
