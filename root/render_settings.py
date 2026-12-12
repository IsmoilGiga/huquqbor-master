"""Deployment settings for the Render HTTPS proxy and same-origin React app."""
import os

from .settings import *  # noqa: F403

hostname = os.environ["RENDER_EXTERNAL_HOSTNAME"]
ALLOWED_HOSTS = [hostname, *[h.strip() for h in os.getenv("DJANGO_ALLOWED_HOSTS", "").split(",") if h.strip()]]
PUBLIC_URL = os.getenv("PUBLIC_URL") or f"https://{hostname}"
CSRF_TRUSTED_ORIGINS = [PUBLIC_URL.rstrip("/")]
CORS_ALLOWED_ORIGINS = []
MIDDLEWARE = list(dict.fromkeys(MIDDLEWARE))
SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
