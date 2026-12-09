"""Fon vazifalari (Celery beat yoki `manage.py run_scheduler`): ushlashlar, avtomatik bekor qilish, eslatmalar,
muddat eslatmalari 7/3/1 kun va 2 soat (NFR-16), reestr qayta tekshiruvi (AC-15), Lex.uz sinxroni (NFR-03),
audio tozalash (AC-36), akkauntni o'chirish (AC-30)."""
from __future__ import annotations

import logging
from datetime import datetime, time, timedelta

from django.conf import settings
from django.core.cache import cache
from django.db import transaction
from django.utils import timezone

from app.services.dispatch import flush_deferred, notify

log = logging.getLogger("huquqbor.scheduler")
MARKS = [("7d", timedelta(days=7)), ("3d", timedelta(days=3)), ("1d", timedelta(days=1)), ("2h", timedelta(hours=2))]


def deadline_reminders() -> int:
    from app.models.cases import Deadline
    now = timezone.now()
    n = 0
    for d in Deadline.objects.filter(done=False, due_at__gte=timezone.localdate() - timedelta(days=1),
                                     due_at__lte=timezone.localdate() + timedelta(days=8)).select_related("owner", "case"):
        due_dt = timezone.make_aware(datetime.combine(d.due_at, d.due_time or time(9, 0)))
        sent = set(d.reminders_sent or [])
        for mark, delta in MARKS:
            if mark in sent or now < due_dt - delta or now > due_dt:
                continue
            when = {"7d": "7 kun", "3d": "3 kun", "1d": "1 kun", "2h": "2 soat"}[mark]
            kind = "hearing" if d.source == "hearing" else "deadline"
            body = f"{d.due_at:%d.%m.%Y}" + (f" {d.due_time:%H:%M}" if d.due_time else "") + \
                   (" · taxminiy, advokat tasdiqlaydi" if d.estimated else "")
            if d.source == "hearing" and d.case:
                body += f" · my.sud.uz: {d.case.my_sud_url}"
            notify(d.owner, kind, f"{when} qoldi: {d.title}", body, related=("Deadline", d.id), critical=True)
            if d.case and d.case.lawyer:
                notify(d.case.lawyer.user, kind, f"{when} qoldi: {d.title}", body, related=("Deadline", d.id), critical=True)
            sent.add(mark)
            n += 1
        if sent != set(d.reminders_sent or []):
            d.reminders_sent = sorted(sent)
            d.save(update_fields=["reminders_sent"])
    return n


def reverify_providers() -> int:
    """BR-05, AC-15: 30 kunda reestr bo'yicha qayta tekshirish; maqom to'xtasa — belgi olinadi, yangi bronlar yopiladi,
    kelgusi bron mijozlariga xabar va muqobil advokatlar."""
    from app.models.marketplace import Booking, ProviderProfile, VerificationCheck
    from app.services.registry import lookup
    from app.services.marketplace import alternatives, cancel
    now = timezone.now()
    n = 0
    for p in ProviderProfile.objects.filter(status="verified", next_check_at__lte=now).select_related("user"):
        found = lookup(p.license_no, p.user.full_name)
        VerificationCheck.objects.create(provider=p, source=found["source"], result=found["result"], raw=found,
                                         decision="auto")
        if found["result"] in ("suspended", "not_found"):
            with transaction.atomic():
                p.status, p.status_note = "suspended", "Reestrda maqom to'xtatilgan (avtomatik qayta tekshiruv)"
                p.verified_at = None
                p.save(update_fields=["status", "status_note", "verified_at"])
                p.slots.filter(status="free").update(status="blocked")
            for b in Booking.objects.filter(provider=p, status__in=("held", "confirmed", "accepted", "reminded")).select_related("client"):
                alts = alternatives(b, exclude_provider=p.id)
                system = type("S", (), {"id": -1, "role": "admin"})()
                try:
                    cancel(b, system, "Advokat maqomi reestrda to'xtatildi")
                except Exception as exc:
                    log.warning("Bronni bekor qilib bo'lmadi %s: %s", b.id, exc)
                notify(b.client, "booking", "Advokat maqomi to'xtatildi — bron bekor qilindi",
                       "To'lov to'liq qaytariladi. Muqobil advokatlar: " + (", ".join(a["name"] for a in alts) or "katalog"),
                       related=("Booking", b.id), data={"alternatives": alts}, critical=True)
            notify(p.user, "system", "Profilingiz vaqtincha yopildi", "Reestrdagi maqomingiz to'xtatilgan ko'rinadi.")
        else:
            p.next_check_at = now + timedelta(days=settings.REVERIFY_DAYS)
            p.save(update_fields=["next_check_at"])
        n += 1
    return n


def process_account_deletions() -> int:
    """AC-30: so'rovdan 30 kun o'tgach shaxsiy ma'lumot o'chiriladi; qonun talab qilgan audit yozuvlari qoladi."""
    from django.contrib.auth import get_user_model

    from app.services.files import delete_encrypted
    from app.services.infra import audit
    from app.models.documents import Document
    User = get_user_model()
    cutoff = timezone.now() - timedelta(days=settings.ACCOUNT_DELETE_DAYS)
    n = 0
    for u in User.objects.filter(deletion_requested_at__lte=cutoff, deleted_at__isnull=True):
        with transaction.atomic():
            for d in Document.objects.filter(owner=u):
                delete_encrypted(d.file_ref)
            Document.objects.filter(owner=u).update(text_enc="", file_ref="", deleted_at=timezone.now(), title="o'chirilgan")
            u.conversations.all().delete()
            u.generated_documents.all().delete()
            u.full_name, u.telegram_id, u.oneid_sub = "", None, ""
            u.phone = f"deleted-{u.id}"
            u.is_active, u.deleted_at = False, timezone.now()
            u.save()
            audit("account.deleted", u, "Akkaunt ma'lumotlari o'chirildi (AC-30)", actor=None, owner_id=u.id)
            n += 1
    return n


def run_all() -> dict:
    from app.services.stt import purge_old_audio
    from app.services.marketplace import auto_cancel_unanswered, expire_holds, send_reminders
    stats = {
        "holds_expired": expire_holds(),
        "auto_cancelled": auto_cancel_unanswered(),
        "booking_reminders": send_reminders(),
        "deadline_reminders": deadline_reminders(),
        "deferred_sent": flush_deferred(),
        "reverified": reverify_providers(),
        "accounts_deleted": process_account_deletions(),
        "audio_purged": purge_old_audio(),
    }
    if not cache.get("lex_sync_done"):
        from app.services.legal import sync_all
        stats["lex_sync"] = sync_all()
        cache.set("lex_sync_done", True, 60 * 60 * 24)
    return stats
