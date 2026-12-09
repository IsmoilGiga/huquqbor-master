"""Shifrlangan fayl ombori (D-05 "o'ta maxfiy"): fayllar diskda faqat shifrlangan holda saqlanadi."""
from __future__ import annotations

import hashlib
import uuid
from pathlib import Path

from django.conf import settings

from app.services.security import decrypt_bytes, encrypt_bytes


def save_encrypted(data: bytes, folder: str) -> str:
    root = Path(settings.PRIVATE_ROOT) / folder
    root.mkdir(parents=True, exist_ok=True)
    name = f"{uuid.uuid4().hex}.bin"
    (root / name).write_bytes(encrypt_bytes(data))
    return f"{folder}/{name}"


def read_encrypted(ref: str) -> bytes:
    path = (Path(settings.PRIVATE_ROOT) / ref).resolve()
    if Path(settings.PRIVATE_ROOT).resolve() not in path.parents:
        raise FileNotFoundError(ref)
    return decrypt_bytes(path.read_bytes())


def delete_encrypted(ref: str) -> None:
    if not ref:
        return
    path = Path(settings.PRIVATE_ROOT) / ref
    if path.is_file():
        path.unlink()


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()
