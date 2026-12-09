"""Bir buyruqda ishga tushirish:  python manage.py run
1) migratsiyalar, 2) baza bo'sh bo'lsa demo ma'lumotlar, 3) server (http://127.0.0.1:8000)"""
import socket

from django.core.management import call_command
from django.core.management.base import BaseCommand, CommandError


def port_busy(addrport):
    host, _, port = addrport.rpartition(":")
    with socket.socket() as s:
        s.settimeout(0.5)
        return s.connect_ex((host or "127.0.0.1", int(port))) == 0


class Command(BaseCommand):
    help = "Migratsiya + demo ma'lumot (baza bo'sh bo'lsa) + server"

    def add_arguments(self, parser):
        parser.add_argument("addrport", nargs="?", default="127.0.0.1:8000")

    def handle(self, *args, **options):
        if not __import__("os").environ.get("RUN_MAIN") and port_busy(options["addrport"]):
            port = options["addrport"].rpartition(":")[2]
            raise CommandError(
                f"{port}-port band: boshqa server (masalan eski HuquqBor yoki boshqa loyiha) ishlab turibdi.\n"
                f"O'sha oynani yoping yoki cmd'da:  netstat -ano | findstr :{port}  -> oxirgi raqam PID,\n"
                f"keyin:  taskkill /F /PID <PID>.  Yoki boshqa portda:  python manage.py run 127.0.0.1:8001")
        self.stdout.write(self.style.SUCCESS(f"HuquqBor: http://{options['addrport']}"))
        call_command("runserver", options["addrport"])
