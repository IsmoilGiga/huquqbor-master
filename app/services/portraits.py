"""Public lawyer portraits. Never serve files from the private document directory."""
from hashlib import sha256
from io import BytesIO
from os import replace
from pathlib import Path
from tempfile import NamedTemporaryFile

from django.conf import settings
from PIL import Image, ImageOps


def portrait_path(profile):
    key = sha256(f"{profile.pk}:{profile.user_id}:{profile.created_at.isoformat()}".encode()).hexdigest()
    return Path(settings.MEDIA_ROOT) / "lawyer-portraits" / f"{key}.jpg"


def portrait_url(profile):
    if profile.status != "verified":
        return None
    try:
        version = portrait_path(profile).stat().st_mtime_ns
    except FileNotFoundError:
        return None
    return f"/api/v1/providers/{profile.pk}/portrait/?v={version}"


def save_portrait(profile, upload, crop=None):
    crop = crop or {}
    x, y = float(crop.get("x", .5)), float(crop.get("y", .5))
    zoom = float(crop.get("zoom", 1))
    if not (0 <= x <= 1 and 0 <= y <= 1 and 1 <= zoom <= 3):
        raise ValueError
    if not upload or upload.size > 5 * 1024 * 1024:
        raise ValueError
    try:
        with Image.open(upload, formats=("JPEG", "PNG", "WEBP")) as image:
            if image.width * image.height > 24000000 or min(image.size) < 100 or getattr(image, "is_animated", False):
                raise ValueError
            oriented = ImageOps.exif_transpose(image)
            w, h = oriented.size
            side = min(w, h) / zoom
            if side < 99.99:
                raise ValueError
            left, top = x * (w - side), y * (h - side)
            target = min(768, round(side))
            square = oriented.crop((round(left), round(top), round(left + side), round(top + side))).convert("RGBA")
            square = square.resize((target, target), Image.Resampling.LANCZOS, reducing_gap=3)
            clean = Image.new("RGB", square.size, "#f2f4f7")
            clean.paste(square, mask=square.getchannel("A"))
            buf = BytesIO()
            clean.save(buf, "JPEG", quality=95, subsampling=0, optimize=True)
    except (OSError, SyntaxError, Image.DecompressionBombError, OverflowError) as exc:
        raise ValueError from exc
    path = portrait_path(profile)
    path.parent.mkdir(parents=True, exist_ok=True)
    with NamedTemporaryFile(dir=path.parent, delete=False) as tmp:
        tmp.write(buf.getvalue())
    try:
        replace(tmp.name, path)
    finally:
        Path(tmp.name).unlink(missing_ok=True)
