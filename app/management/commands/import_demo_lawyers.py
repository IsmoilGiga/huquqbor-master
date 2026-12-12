import json
from pathlib import Path

import pyotp
from django.conf import settings
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from app.management.commands.seed_demo import Command as SeedDemo
from app.models.accounts import User
from app.models.marketplace import LegalFormation, ProviderProfile, ServicePackage


class Command(BaseCommand):
    help = "Restore the seven demo lawyer profiles without replacing existing accounts."

    @transaction.atomic
    def handle(self, *args, **options):
        rows = json.loads((Path(settings.BASE_DIR) / "app/data/demo-lawyers.json").read_text(encoding="utf-8"))
        slots = SeedDemo()
        slots.today = timezone.localdate()
        created = 0
        for row in rows:
            user = User.objects.filter(phone=row["phone"]).first()
            if user:
                if not user.is_demo or user.role != "lawyer":
                    raise CommandError("A demo number belongs to a different account.")
                if ProviderProfile.objects.filter(user=user, license_no=row["profile"]["license_no"]).exists():
                    continue
                if ProviderProfile.objects.filter(user=user).exists():
                    raise CommandError("Existing lawyer has a different licence.")
            else:
                user = User.objects.create_user(row["phone"], full_name=row["name"], role="lawyer",
                                               is_demo=True, totp_enabled=True, totp_secret=pyotp.random_base32())
            org = row["formation"]
            formation = None
            if org:
                formation, _ = LegalFormation.objects.get_or_create(name=org["name"], is_demo=True, defaults=org)
            profile = ProviderProfile.objects.create(user=user, formation=formation, **row["profile"])
            for package in row["packages"]:
                ServicePackage.objects.create(provider=profile, **package)
            if profile.status == "verified":
                slots._slots(profile)
            created += 1
        self.stdout.write(f"Demo lawyer accounts checked: {len(rows)}. New profiles: {created}.")
