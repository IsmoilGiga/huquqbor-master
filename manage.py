#!/usr/bin/env python
"""Django boshqaruv fayli.  Ishga tushirish:  python manage.py run

Har ishga tushganda requirements.txt tekshiriladi: o'zgargan bo'lsa (yoki birinchi marta),
kutubxonalar avtomatik o'rnatiladi (sync). .env yo'q bo'lsa .env.example dan yaratiladi."""
import hashlib
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def sync_requirements():
    req = ROOT / "requirements.txt"
    if not req.exists() or os.environ.get("RUN_MAIN"):      # autoreload qayta ishga tushirganda tekshirilmaydi
        return
    marker = Path(sys.prefix) / ".huquqbor-requirements"
    digest = hashlib.sha256(req.read_bytes()).hexdigest()
    if marker.exists() and marker.read_text() == digest:
        return
    print("Kutubxonalar o'rnatilmoqda (requirements.txt)... birinchi marta 2-5 daqiqa")
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "-r", str(req)])
    marker.write_text(digest)


def prepare_db():
    """runserver/run oldidan: migratsiyalar + baza bo'sh bo'lsa demo ma'lumotlar (qaysi Run bilan ochilsa ham)."""
    if len(sys.argv) < 2 or sys.argv[1] not in ("runserver", "run") or os.environ.get("RUN_MAIN"):
        return
    import django
    from django.core.management import call_command
    django.setup()
    call_command("migrate", interactive=False, verbosity=0)
    from django.conf import settings
    from app.models import User
    if settings.DEMO_MODE and not User.objects.exists():
        print("Baza bo'sh - demo ma'lumotlar yuklanmoqda...")
        call_command("seed_demo")
    call_command("import_official_sources")


if __name__ == "__main__":
    sync_requirements()
    if not (ROOT / ".env").exists() and (ROOT / ".env.example").exists():
        shutil.copy(ROOT / ".env.example", ROOT / ".env")
        print(".env yaratildi (.env.example dan)")
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "root.settings")
    prepare_db()
    from django.core.management import execute_from_command_line
    execute_from_command_line(sys.argv)
