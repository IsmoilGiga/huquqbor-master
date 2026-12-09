"""AI-19: bildirishnoma agenti. Sokin soatlarda oddiy xabar kechiktiriladi; muddat va shoshilinch xabar (critical)
kechiktirilmaydi va o'chirib bo'lmaydi (RM-6). Kanal ishlamasa — keyingi kanal (NFR-16)."""
from __future__ import annotations

import html
from datetime import datetime, timedelta

from django.utils import timezone

from app.services.channels import send_sms, send_telegram
from app.models.notifications import Notification


def _in_quiet_hours(user, now: datetime) -> bool:
    s, e = user.quiet_hours_start, user.quiet_hours_end
    if s is None or e is None or s == e:
        return False
    h = timezone.localtime(now).hour
    return s <= h < e if s < e else (h >= s or h < e)


def _quiet_end(user, now: datetime) -> datetime:
    local = timezone.localtime(now)
    end = local.replace(hour=user.quiet_hours_end or 8, minute=0, second=0, microsecond=0)
    if end <= local:
        end += timedelta(days=1)
    return end


def notify(user, kind: str, title: str, body: str = "", *, related: tuple | None = None, critical: bool = False,
           data: dict | None = None, at: datetime | None = None) -> Notification:
    critical = critical or kind in ("deadline", "hearing", "emergency")
    n = Notification.objects.create(user=user, kind=kind, title=title[:200], body=body, critical=critical,
                                    data=data or {}, related_type=related[0] if related else "",
                                    related_id=related[1] if related else None, scheduled_for=at)
    now = timezone.now()
    if at and at > now:
        n.status = "deferred"
        n.save(update_fields=["status"])
        return n
    if not critical and _in_quiet_hours(user, now):
        n.status, n.scheduled_for = "deferred", _quiet_end(user, now)
        n.save(update_fields=["status", "scheduled_for"])
        return n
    deliver(n)
    return n


def deliver(n: Notification) -> bool:
    user = n.user
    prefs = (user.notification_prefs or {}).get("channels") or ["telegram", "sms", "inapp"]
    if n.critical and "inapp" not in prefs:
        prefs = list(prefs) + ["inapp"]
    text = f"<b>{html.escape(n.title)}</b>\n{html.escape(n.body)}" if n.body else f"<b>{html.escape(n.title)}</b>"
    tried = []
    ok_channel = ""
    for ch in prefs:
        tried.append(ch)
        if ch == "telegram" and user.telegram_id and send_telegram(user.telegram_id, text):
            ok_channel = "telegram"
            break
        if ch == "sms" and n.critical and user.phone.startswith("+") and send_sms(user.phone, f"HuquqBor: {n.title}. {n.body}"[:300]):
            ok_channel = "sms"
            break
        if ch == "inapp":
            ok_channel = "inapp"
            break
    n.channels, n.delivered_via = tried, ok_channel
    n.status = "sent" if ok_channel else "failed"
    n.sent_at = timezone.now()
    n.save(update_fields=["channels", "delivered_via", "status", "sent_at"])
    return bool(ok_channel)


def flush_deferred() -> int:
    now = timezone.now()
    count = 0
    for n in Notification.objects.filter(status="deferred", scheduled_for__lte=now).select_related("user")[:500]:
        deliver(n)
        count += 1
    return count
