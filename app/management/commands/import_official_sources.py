from django.core.management.base import BaseCommand

from app.services.official_sources import install_official_sources


class Command(BaseCommand):
    help = "Import the reviewed Russian and Uzbek LexUZ article snapshots bundled with HuquqBor."

    def handle(self, *args, **options):
        count = install_official_sources()
        self.stdout.write(self.style.SUCCESS(f"LexUZ: {count} article texts added."))
