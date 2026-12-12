#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
export DJANGO_SETTINGS_MODULE=root.render_settings DJANGO_DEBUG=0 HUQUQBOR_DEMO=0

# For the free demo the SQLite file and its keys share the same filesystem.
# An external database needs stable keys configured in Render Environment.
if [[ -z "${DATABASE_URL:-}" ]]; then
  umask 077
  mkdir -p .runtime
  if [[ ! -s .runtime/keys ]]; then
    python -c 'import secrets; from cryptography.fernet import Fernet; print(secrets.token_hex(48), Fernet.generate_key().decode(), secrets.token_hex(48))' > .runtime/keys.new
    mv .runtime/keys.new .runtime/keys
  fi
  read -r signing encryption payment < .runtime/keys
  export DJANGO_SECRET_KEY="${DJANGO_SECRET_KEY:-$signing}"
  export FIELD_ENCRYPTION_KEY="${FIELD_ENCRYPTION_KEY:-$encryption}"
  export SANDBOX_PAYMENT_SECRET="${SANDBOX_PAYMENT_SECRET:-$payment}"
fi
python -c 'import os; from cryptography.fernet import Fernet; Fernet(os.environ["FIELD_ENCRYPTION_KEY"].encode())'
python -m django migrate --noinput
python -m django import_official_sources
python -m django import_demo_lawyers
exec gunicorn root.wsgi:application --bind "0.0.0.0:${PORT:-10000}" --workers 1 --threads 4 --timeout 180 --access-logfile -
