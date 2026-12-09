"""AI-20 ovozli kiritish: O'zbek STT (Muxlisa yoki Aisha, OQ-17). Kalit bo'lmasa — sandbox: matnni foydalanuvchi
o'zi tasdiqlaydi/tuzatadi. Audio 24 soatdan keyin o'chiriladi (AC-36)."""
from __future__ import annotations

import logging
from datetime import timedelta
from pathlib import Path

import httpx
from django.conf import settings
from django.utils import timezone

from app.services.files import save_encrypted

log = logging.getLogger(__name__)
ENDPOINTS = {"muxlisa": "https://api.muxlisa.uz/v1/stt", "aisha": "https://back.aisha.group/api/v1/stt/post/"}


def transcribe(audio: bytes, *, lang: str = "uz", hint: str = "") -> dict:
    ref = save_encrypted(audio, "audio")   # vaqtinchalik; tozalash buyrug'i 24 soatdan keyin o'chiradi
    provider = settings.STT_PROVIDER
    if provider in ENDPOINTS and settings.STT_API_KEY:
        try:
            resp = httpx.post(ENDPOINTS[provider], files={"audio": ("voice.ogg", audio, "audio/ogg")},
                              data={"language": lang}, timeout=30,
                              headers={"Authorization": f"Bearer {settings.STT_API_KEY}", "x-api-key": settings.STT_API_KEY})
            resp.raise_for_status()
            data = resp.json()
            text = data.get("text") or data.get("transcript") or data.get("result", {}).get("text", "")
            return {"text": text, "provider": provider, "audio_ref": ref, "needs_confirmation": True}
        except Exception as exc:
            log.warning("STT xatosi: %s", exc)
    return {"text": hint, "provider": "sandbox", "audio_ref": ref, "needs_confirmation": True,
            "note": "Ovozni matnga aylantirish xizmati ulanmagan (OQ-17). Matnni yozib tasdiqlang."}


def purge_old_audio(hours: int | None = None) -> int:
    root = Path(settings.PRIVATE_ROOT) / "audio"
    if not root.is_dir():
        return 0
    cutoff = (timezone.now() - timedelta(hours=settings.AUDIO_RETENTION_HOURS if hours is None else hours)).timestamp()
    n = 0
    for f in root.glob("*.bin"):
        if f.stat().st_mtime < cutoff:
            f.unlink()
            n += 1
    return n
