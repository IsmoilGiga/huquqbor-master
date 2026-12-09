"""Install the reviewed LexUZ extract, keeping independent database imports and history intact."""
import hashlib
import json
from datetime import date, datetime, time, timezone
from pathlib import Path

from django.contrib.contenttypes.models import ContentType
from django.db import transaction

from app.models.legal import ActVersion, Article, LegalAct
from app.services.legal import build_chunks
from app.services.legal_search import bump_index

SNAPSHOT = Path(__file__).resolve().parents[1] / "data" / "official" / "lexuz-2026-12-04.json"


@transaction.atomic
def install_official_sources():
    snapshot = json.loads(SNAPSHOT.read_text(encoding="utf-8"))
    checked = datetime.combine(date.fromisoformat(snapshot["checked_on"]), time.min, tzinfo=timezone.utc)
    added = 0
    # The shared row serializes simultaneous imports on PostgreSQL.
    ContentType.objects.select_for_update().get(app_label="app", model="legalact")
    for record in snapshot["acts"]:
        key = f"LEXUZ-EXCERPTS-{record['id']}"
        act, _ = LegalAct.objects.get_or_create(act_no=key, defaults={
            "title": record["title"], "short_title": record["short_title"], "kind": "kodeks",
            "lang": record["lang"], "area": record["area"], "is_demo": False, "is_official": True,
            # The ordinary, whole-act sync must never overwrite this partial snapshot.
            # Each version carries the official, edition-specific source URL.
            "source_url": "",
        })
        start = date.fromisoformat(record["valid_from"])
        end = date.fromisoformat(record["valid_to"]) if record["valid_to"] else None
        digest = hashlib.sha256(json.dumps(record, sort_keys=True, ensure_ascii=False).encode()).hexdigest()
        existing = act.versions.filter(valid_from=start).first()
        if existing:
            if existing.text_hash != digest:
                raise ValueError(f"{key}: conflicting edition for {start}")
            continue
        if act.versions.exists():
            raise ValueError(f"{key}: overlapping history must be reviewed before import")
        version = ActVersion.objects.create(act=act, label=f"LexUZ · {start.isoformat()}",
                                            valid_from=start, valid_to=end, checked_at=checked,
                                            source_url=record["version_url"], text_hash=digest)
        for index, row in enumerate(record["articles"]):
            Article.objects.create(act=act, version=version, article_no=row["number"], title=row["title"],
                                   path=f"lex-anchor:{row['anchor']}", text=row["text"],
                                   order=index, lang=record["lang"])
        build_chunks(version)
        added += len(record["articles"])
    if added:
        transaction.on_commit(bump_index)
    return added
