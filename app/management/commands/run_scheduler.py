import time

from django.core.management.base import BaseCommand

from app.services.tasks import run_all


class Command(BaseCommand):
    help = "Fon vazifalari (har 60 soniyada): ushlash, eslatmalar, qayta tekshiruv, Lex.uz sinxroni"

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true")
        parser.add_argument("--interval", type=int, default=60)

    def handle(self, *args, **opts):
        while True:
            stats = run_all()
            self.stdout.write(f"{time.strftime('%H:%M:%S')} {stats}")
            if opts["once"]:
                break
            time.sleep(opts["interval"])
