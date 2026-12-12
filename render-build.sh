#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
python -m pip install -r requirements.txt
npm --prefix templates ci --include=dev --no-audit --no-fund
npm --prefix templates run build
test -s templates/dist/index.html
# collectstatic needs no runtime credentials or database connection.
DJANGO_SETTINGS_MODULE=root.render_settings DJANGO_SECRET_KEY=build-only FIELD_ENCRYPTION_KEY=build-only SANDBOX_PAYMENT_SECRET=build-only python -m django collectstatic --noinput
