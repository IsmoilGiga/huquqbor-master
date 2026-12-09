"""OneID (OAuth 2.0) adapteri. Kalitlar bo'lmasa — sandbox: kod 'sandbox:<pinfl>:<telefon>:<F.I.Sh>' shaklida."""
from __future__ import annotations

import logging

import httpx
from django.conf import settings

log = logging.getLogger(__name__)


def exchange_code(code: str) -> dict | None:
    if not code:
        return None
    if not settings.ONEID_CLIENT_ID:
        if not (settings.DEMO_MODE and code.startswith("sandbox:")):
            return None
        parts = (code.split(":", 3) + ["", "", ""])[:4]
        _, pinfl, phone, name = parts
        return {"sub": f"oneid-{pinfl or '00000000000000'}", "phone": phone, "full_name": name or "OneID foydalanuvchi"}
    try:
        with httpx.Client(timeout=15) as client:
            token = client.post(settings.ONEID_URL, data={
                "grant_type": "one_authorization_code", "client_id": settings.ONEID_CLIENT_ID,
                "client_secret": settings.ONEID_CLIENT_SECRET, "code": code,
                "redirect_uri": f"{settings.PUBLIC_URL}/oneid/callback"}).json()
            info = client.post(settings.ONEID_URL, data={
                "grant_type": "one_access_token_identify", "client_id": settings.ONEID_CLIENT_ID,
                "client_secret": settings.ONEID_CLIENT_SECRET, "access_token": token.get("access_token", ""),
                "scope": "myportal"}).json()
    except Exception as exc:  # tarmoq xatosi
        log.warning("OneID xatosi: %s", exc)
        return None
    if not info.get("pin"):
        return None
    return {"sub": f"oneid-{info['pin']}", "phone": info.get("mob_phone_no", ""), "full_name": info.get("full_name", "")}
