import os
from pathlib import Path
import dj_database_url
from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')
SECRET_KEY = os.getenv("SECRET_KEY", "dev-only-change-this-key")
# Railway terminates HTTPS at its proxy. Never expose Django's debug page
# in a Railway deployment, even if an old Railway variable still says DEBUG=True.
# Outside Railway, DEBUG remains configurable for local development.
_is_railway = bool(os.getenv("RAILWAY_PUBLIC_DOMAIN") or os.getenv("RAILWAY_ENVIRONMENT"))
DEBUG = False if _is_railway else os.getenv("DEBUG", "True").strip().lower() == "true"

# Include Railway's assigned public hostname automatically. The explicit
# ALLOWED_HOSTS setting remains supported for custom domains and local hosts.
ALLOWED_HOSTS = [
    x.strip() for x in os.getenv("ALLOWED_HOSTS", "127.0.0.1,localhost").split(",")
    if x.strip()
]
_railway_domain = os.getenv("RAILWAY_PUBLIC_DOMAIN", "").strip()
if _railway_domain:
    _railway_host = _railway_domain.split(":", 1)[0].removeprefix("https://").removeprefix("http://").strip("/")
    if _railway_host and _railway_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(_railway_host)

# Django 5 requires scheme-qualified trusted origins. Accept either full URLs
# or bare hostnames in the environment variable, and add Railway's own domain.
CSRF_TRUSTED_ORIGINS = []
for _origin in os.getenv("CSRF_TRUSTED_ORIGINS", "").split(","):
    _origin = _origin.strip().rstrip("/")
    if not _origin:
        continue
    if not _origin.startswith(("http://", "https://")):
        _origin = "https://" + _origin
    if _origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_origin)
if _railway_domain:
    _railway_origin = _railway_domain.strip().rstrip("/")
    if not _railway_origin.startswith(("http://", "https://")):
        _railway_origin = "https://" + _railway_origin
    if _railway_origin not in CSRF_TRUSTED_ORIGINS:
        CSRF_TRUSTED_ORIGINS.append(_railway_origin)

# Railway may expose the same service through its generated *.up.railway.app
# hostname and a separately configured public/custom domain. Trust the Railway
# generated HTTPS host pattern as well, so CSRF Origin/Referer validation does
# not fail when a browser reaches the service through that assigned hostname.
# Django still requires a valid CSRF token; this does not disable CSRF checks.
_railway_wildcard_origin = "https://*.up.railway.app"
if _railway_wildcard_origin not in CSRF_TRUSTED_ORIGINS:
    CSRF_TRUSTED_ORIGINS.append(_railway_wildcard_origin)

# Honour the original HTTPS scheme forwarded by Railway so Django's CSRF,
# secure-cookie and request-security checks work behind its TLS proxy.
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
USE_X_FORWARDED_HOST = True
CSRF_COOKIE_SECURE = not DEBUG
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SAMESITE = "Lax"
SESSION_COOKIE_SAMESITE = "Lax"

# Additional browser-side security headers for the public Railway deployment.
# HSTS is enabled for this hostname only (no includeSubDomains on Railway's
# shared domain). It does not change Google's Safe Browsing reputation.
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_REFERRER_POLICY = "same-origin"
X_FRAME_OPTIONS = "DENY"
SECURE_CROSS_ORIGIN_OPENER_POLICY = "same-origin"
SECURE_HSTS_SECONDS = 31536000 if _is_railway else 0
SECURE_HSTS_INCLUDE_SUBDOMAINS = False
SECURE_HSTS_PRELOAD = False

INSTALLED_APPS = [
    "django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
    "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles",
    "portal.apps.PortalConfig",
]
MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "portal.middleware.MemberModuleAccessMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]
ROOT_URLCONF = "config.urls"
TEMPLATES = [{
    "BACKEND": "django.template.backends.django.DjangoTemplates",
    "DIRS": [BASE_DIR / "templates"],
    "APP_DIRS": True,
    "OPTIONS": {"context_processors": [
        "django.template.context_processors.request",
        "django.contrib.auth.context_processors.auth",
        "django.contrib.messages.context_processors.messages",
        "portal.context_processors.site_settings",
        "portal.context_processors.thrift_navigation",
    ]},
}]
WSGI_APPLICATION = "config.wsgi.application"
# Prefer explicitly configured MySQL host/port variables when supplied.
# This is important for Railway's public TCP proxy (for example,
# iriguchi.proxy.rlwy.net:52214). DATABASE_URL is used only when no
# explicit host is configured, so a stale URL cannot silently override them.
_db_host = os.getenv("DB_HOST") or os.getenv("MYSQLHOST")
_db_port_raw = os.getenv("DB_PORT") or os.getenv("MYSQLPORT")
if _db_host:
    _db_port_raw = _db_port_raw or "3306"
    try:
        _db_port = int(_db_port_raw)
    except (TypeError, ValueError):
        raise RuntimeError(
            f"Invalid database port {_db_port_raw!r}. Set DB_PORT (or MYSQLPORT) "
            "to the numeric MySQL port, not the web application's PORT."
        )
    if not 1 <= _db_port <= 65535:
        raise RuntimeError(f"Database port {_db_port} is outside the valid range 1-65535.")
    DATABASES = {"default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": os.getenv("DB_NAME") or os.getenv("MYSQLDATABASE", "uniben_alumni_kwale"),
        "USER": os.getenv("DB_USER") or os.getenv("MYSQLUSER", "root"),
        "PASSWORD": os.getenv("DB_PASSWORD") or os.getenv("MYSQLPASSWORD", ""),
        "HOST": _db_host,
        "PORT": _db_port,
        "OPTIONS": {"charset": "utf8mb4"},
        "CONN_MAX_AGE": 600,
    }}
else:
    DATABASE_URL = os.getenv("DATABASE_URL")
    if DATABASE_URL:
        DATABASES = {"default": dj_database_url.parse(DATABASE_URL, conn_max_age=600)}
    else:
        DATABASES = {"default": {
            "ENGINE": "django.db.backends.mysql",
            "NAME": os.getenv("DB_NAME", "uniben_alumni_kwale"),
            "USER": os.getenv("DB_USER", "root"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": "127.0.0.1",
            "PORT": 3307,
            "OPTIONS": {"charset": "utf8mb4"},
        }}
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]
LANGUAGE_CODE = "en-gb"
TIME_ZONE = "Africa/Lagos"
USE_I18N = True
USE_TZ = True
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
# On Railway, uploaded member photographs must live on a mounted persistent
# volume. Set MEDIA_ROOT=/data/media and mount a Railway Volume at /data.
# Keep the local development default unchanged.
_default_media_root = "/data/media" if _is_railway else str(BASE_DIR / "media")
MEDIA_ROOT = Path(os.getenv("MEDIA_ROOT", _default_media_root)).expanduser()
MEDIA_ROOT.mkdir(parents=True, exist_ok=True)
# Store every uploaded file (including payment, thrift and loan receipt evidence)
# in the configured persistent media directory. On Railway this is /data/media
# when the service volume is mounted at /data; locally it remains BASE_DIR/media.
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
        "OPTIONS": {"location": str(MEDIA_ROOT), "base_url": MEDIA_URL},
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
# Use the actual login route defined in portal/urls.py. Without LOGIN_URL,
# Django defaults to /accounts/login/, which is not this project's login path.
LOGIN_URL = "/login/"
LOGIN_REDIRECT_URL = "dashboard"
LOGOUT_REDIRECT_URL = "home"
# Email delivery follows the working LG Financial Management project's rules:
# configure EMAIL_HOST to activate SMTP; otherwise use the console backend
# for local development. DEFAULT_FROM_EMAIL is optional.
EMAIL_HOST = os.getenv("EMAIL_HOST", "").strip()
if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
    EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "true").strip().lower() in {"1", "true", "yes", "on"}
    EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "false").strip().lower() in {"1", "true", "yes", "on"}
    EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "").strip()
    EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "").strip()
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
    EMAIL_PORT = 587
    EMAIL_USE_TLS = True
    EMAIL_USE_SSL = False
    EMAIL_HOST_USER = ""
    EMAIL_HOST_PASSWORD = ""
# Keep SMTP connection attempts shorter than the Gunicorn worker timeout.
# Invalid or excessive environment values must not leave password-reset POSTs
# blocked long enough for Gunicorn to kill the worker.
try:
    EMAIL_TIMEOUT = max(3, min(int(os.getenv("EMAIL_TIMEOUT", "8")), 10))
except (TypeError, ValueError):
    EMAIL_TIMEOUT = 8
DEFAULT_FROM_EMAIL = os.getenv("DEFAULT_FROM_EMAIL", EMAIL_HOST_USER or "no-reply@unibenalumni-kwale.org")
SERVER_EMAIL = os.getenv("SERVER_EMAIL", DEFAULT_FROM_EMAIL)
PAYSTACK_SECRET_KEY = os.getenv("PAYSTACK_SECRET_KEY", "")
PAYSTACK_PUBLIC_KEY = os.getenv("PAYSTACK_PUBLIC_KEY", "")
PAYSTACK_CALLBACK_URL = os.getenv("PAYSTACK_CALLBACK_URL", "")


# Password-reset diagnostics are sent to stdout so Railway runtime logs show
# the underlying exception without exposing it to the browser.
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "handlers": {"console": {"class": "logging.StreamHandler"}},
    "root": {"handlers": ["console"], "level": "INFO"},
    "loggers": {
        "portal.auth_views": {"handlers": ["console"], "level": "INFO", "propagate": False},
    },
}
