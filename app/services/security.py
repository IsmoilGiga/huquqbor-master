"""Shifrlash (NFR-05: AES — Fernet/AES-128-CBC+HMAC; production da KMS kaliti), PII maskalash (AI-G2, AC-31),
imzolangan qisqa muddatli fayl havolalari (≤ 15 daqiqa) va qarshi taraf nomini xeshlash (D-13)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import re
import time
from functools import lru_cache

from cryptography.fernet import Fernet, InvalidToken
from django.conf import settings

from app.services.text import cyr_to_lat, normalize_apostrophes


@lru_cache(maxsize=1)
def _fernet() -> Fernet:
    key = settings.FIELD_ENCRYPTION_KEY
    if not key:
        key = base64.urlsafe_b64encode(hashlib.sha256(("enc:" + settings.SECRET_KEY).encode()).digest()).decode()
    return Fernet(key.encode() if isinstance(key, str) else key)


def encrypt_bytes(data: bytes) -> bytes:
    return _fernet().encrypt(data)


def decrypt_bytes(token: bytes) -> bytes:
    return _fernet().decrypt(bytes(token))


def encrypt_text(text: str) -> str:
    return encrypt_bytes((text or "").encode("utf-8")).decode("ascii") if text else ""


def decrypt_text(token: str) -> str:
    if not token:
        return ""
    try:
        return decrypt_bytes(token.encode("ascii")).decode("utf-8")
    except (InvalidToken, ValueError):
        return ""


# ------------------------------------------------------------------ PII maskalash
_PATTERNS = [
    ("PASSPORT", re.compile(r"\b[A-Z]{2}\s?\d{7}\b")),
    ("PINFL", re.compile(r"\b\d{14}\b")),
    ("PHONE", re.compile(r"(?<![\d+])(?:\+?998[\s\-()]*)?\d{2}[\s\-()]*\d{3}[\s\-]*\d{2}[\s\-]*\d{2}(?!\d)")),
    ("STIR", re.compile(r"\b(?:STIR|INN|ИНН|СТИР)\s*:?\s*\d{9}\b|\b[2-6]\d{8}\b", re.IGNORECASE)),
    ("CARD", re.compile(r"\b(?:8600|9860|5614|4\d{3}|5\d{3})[\s\-]?\d{4}[\s\-]?\d{4}[\s\-]?\d{4}\b")),
    ("EMAIL", re.compile(r"\b[\w.+-]+@[\w-]+\.[\w.]+\b")),
    ("ADDRESS", re.compile(r"\b[\w'ʻ’-]+\s(?:ko'chasi|ko‘chasi|кўчаси|улица|ул\.|mahallasi|маҳалласи|tumani|туман)"
                           r"(?:[,\s]+(?:\d+[-\w]*\s*(?:uy|xonadon|kv|дом|кв)\.?\s*\d*))?", re.IGNORECASE)),
    ("NAME", re.compile(r"(?:(?:ismim|men|mening ismim|меня зовут|я)\s+)([A-ZА-ЯЎҚҒҲ][a-zа-яўқғҳ'ʻ’]+(?:\s[A-ZА-ЯЎҚҒҲ][a-zа-яўқғҳ'ʻ’]+)?)")),
]


def mask_pii(text: str, extra_names: list[str] | None = None) -> tuple[str, dict[str, str]]:
    """Ism, telefon, manzil, pasport, STIR, karta va emailni tokenlarga almashtiradi. (maskalangan_matn, xarita)."""
    mapping: dict[str, str] = {}
    counters: dict[str, int] = {}

    def token_for(kind: str, value: str) -> str:
        for tok, val in mapping.items():
            if val == value:
                return tok
        counters[kind] = counters.get(kind, 0) + 1
        tok = f"[{kind}_{counters[kind]}]"
        mapping[tok] = value
        return tok

    out = text or ""
    for name in sorted({n for n in (extra_names or []) if n and len(n) > 2}, key=len, reverse=True):
        out = re.sub(re.escape(name), lambda m: token_for("NAME", m.group(0)), out, flags=re.IGNORECASE)
    for kind, pattern in _PATTERNS:
        if kind == "NAME":
            out = pattern.sub(lambda m: m.group(0).replace(m.group(1), token_for("NAME", m.group(1))), out)
        else:
            out = pattern.sub(lambda m, k=kind: token_for(k, m.group(0)), out)
    return out, mapping


def unmask(text: str, mapping: dict[str, str]) -> str:
    for tok, val in mapping.items():
        text = text.replace(tok, val)
    return text


def contains_pii(text: str) -> bool:
    masked, mapping = mask_pii(text)
    return bool(mapping)


# ------------------------------------------------------------------ qarshi taraf (konflikt, AI-14)
_LEGAL_FORMS = r"\b(mchj|xk|aj|qk|ok|yatt|оoo|ооо|ао|чп|ип|llc|ltd|jsc|mas'uliyati cheklangan jamiyat|xususiy korxona)\b"


def normalize_party(name: str) -> str:
    """'«Ofis Servis» MChJ' == 'OFIS SERVIS' == 'Офис Сервис МЧЖ'."""
    text = normalize_apostrophes(name or "").strip()
    text = cyr_to_lat(text).lower()
    text = re.sub(_LEGAL_FORMS, " ", text)
    text = re.sub(r"[«»\"'.,()\-]", " ", text)
    return re.sub(r"\s+", " ", text).strip()


def party_hash(name: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), normalize_party(name).encode(), hashlib.sha256).hexdigest()


def party_shingles(name: str) -> list[str]:
    """Noaniq moslash uchun 3-harfli bo'laklarning xeshlari (asl nom saqlanmaydi)."""
    norm = normalize_party(name).replace(" ", "")
    grams = {norm[i:i + 3] for i in range(max(1, len(norm) - 2))}
    return sorted(hmac.new(settings.SECRET_KEY.encode(), g.encode(), hashlib.sha1).hexdigest()[:12] for g in grams)


def shingle_similarity(a: list[str], b: list[str]) -> float:
    sa, sb = set(a), set(b)
    return len(sa & sb) / len(sa | sb) if sa and sb else 0.0


# ------------------------------------------------------------------ imzolangan havolalar
def sign_link(kind: str, object_id: int, user_id: int, minutes: int | None = None) -> str:
    exp = int(time.time()) + 60 * (minutes or settings.FILE_LINK_MINUTES)
    payload = f"{kind}:{object_id}:{user_id}:{exp}"
    sig = hmac.new(settings.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    return base64.urlsafe_b64encode(f"{payload}:{sig}".encode()).decode().rstrip("=")


def verify_link(token: str, kind: str) -> tuple[int, int] | None:
    try:
        raw = base64.urlsafe_b64decode(token + "=" * (-len(token) % 4)).decode()
        k, obj, user, exp, sig = raw.split(":")
    except Exception:
        return None
    payload = f"{k}:{obj}:{user}:{exp}"
    good = hmac.new(settings.SECRET_KEY.encode(), payload.encode(), hashlib.sha256).hexdigest()[:32]
    if k != kind or not hmac.compare_digest(good, sig) or int(exp) < time.time():
        return None
    return int(obj), int(user)
