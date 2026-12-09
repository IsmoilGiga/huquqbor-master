"""Yetkazish kanallari: Telegram (Bot API), SMS (Eskiz uslubida), ilova ichida. Kalit bo'lmasa — sandbox (log)."""
from __future__ import annotations

import logging

import httpx
from django.conf import settings
from django.core.cache import cache

log = logging.getLogger("huquqbor.notify")
OUTBOX: list[dict] = []   # sandbox/test uchun yuborilganlar


def send_sms(phone: str, text: str) -> bool:
    if settings.SMS_PROVIDER == "eskiz" and settings.SMS_EMAIL:
        try:
            token = cache.get("eskiz_token")
            with httpx.Client(timeout=15) as client:
                if not token:
                    r = client.post("https://notify.eskiz.uz/api/auth/login",
                                    data={"email": settings.SMS_EMAIL, "password": settings.SMS_PASSWORD})
                    token = r.json()["data"]["token"]
                    cache.set("eskiz_token", token, 60 * 60 * 24 * 25)
                r = client.post("https://notify.eskiz.uz/api/message/sms/send",
                                headers={"Authorization": f"Bearer {token}"},
                                data={"mobile_phone": phone.lstrip("+"), "message": text, "from": settings.SMS_FROM})
                return r.status_code < 300
        except Exception as exc:
            log.warning("SMS xatosi: %s", exc)
            return False
    OUTBOX.append({"channel": "sms", "to": phone, "text": text})
    log.info("[sandbox SMS] %s: %s", phone, text)
    return True


def send_telegram(chat_id: int | None, text: str) -> bool:
    if not chat_id:
        return False
    if not settings.TELEGRAM_BOT_TOKEN:
        OUTBOX.append({"channel": "telegram", "to": chat_id, "text": text})
        return True
    try:
        r = httpx.post(f"https://api.telegram.org/bot{settings.TELEGRAM_BOT_TOKEN}/sendMessage",
                       json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
                       timeout=15)
        return r.status_code == 200
    except Exception as exc:
        log.warning("Telegram xatosi: %s", exc)
        return False
