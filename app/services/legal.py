"""F-3.1 Lex.uz importi, AI-04 qonun o'zgarishi kuzatuvi (AC-05), BR-14 'Qayta ko'rilmoqda' holati."""
from __future__ import annotations

import hashlib
import logging
import re
from datetime import date, timedelta

import httpx
from bs4 import BeautifulSoup
from django.db import transaction
from django.utils import timezone

from app.models.legal import ActVersion, Article, Chunk, LawChange, LawSubscription, LegalAct
from app.services.legal_search import bump_index, chunk_payload

log = logging.getLogger(__name__)
ARTICLE_RE = re.compile(r"^\s*(?:(\d+[\-\d¹²³]*)\s*-\s*modda|(\d+[\-\d]*)-модда|Статья\s+(\d+[\-\d]*))\.?\s*(.*)$", re.I)


def build_chunks(version: ActVersion) -> int:
    Chunk.objects.filter(version=version).delete()
    rows = []
    for art in version.articles.all():
        terms, vec = chunk_payload(art.text, f"{art.title} {version.act.title}")
        rows.append(Chunk(article=art, version=version, text=art.text, terms=terms, vector=vec))
    Chunk.objects.bulk_create(rows)
    bump_index()
    return len(rows)


def parse_articles(text: str) -> list[dict]:
    """Matndan moddalarni ajratadi: '12-modda. Sarlavha' / '12-модда.' / 'Статья 12.'."""
    articles, current = [], None
    for raw in (text or "").splitlines():
        line = raw.strip()
        if not line:
            continue
        m = ARTICLE_RE.match(line)
        if m:
            if current:
                articles.append(current)
            no = m.group(1) or m.group(2) or m.group(3)
            current = {"article_no": no, "title": m.group(4).strip(" ."), "text": []}
        elif current:
            current["text"].append(line)
    if current:
        articles.append(current)
    return [dict(a, text="\n".join(a["text"])) for a in articles if a["text"]]


def html_to_text(html: str) -> str:
    soup = BeautifulSoup(html, "html.parser")
    for tag in soup(["script", "style", "nav", "header", "footer"]):
        tag.decompose()
    blocks = soup.select(".CLAUSE_DEFAULT, .ACT_TEXT, .TEXT_HEADER_DEFAULT, .ACT_TITLE, p, h3, h4") or [soup]
    lines = [b.get_text(" ", strip=True) for b in blocks]
    return "\n".join(line for line in lines if line)


@transaction.atomic
def import_act_text(act: LegalAct, text: str, *, valid_from: date | None = None, source_url: str = "",
                    label: str = "") -> tuple[ActVersion, LawChange | None]:
    """Yangi matn bo'lsa — yangi tahrir yaratiladi, eskisining amal qilish davri yopiladi va o'zgarish qayta ishlanadi."""
    text_hash = hashlib.sha256(text.encode("utf-8")).hexdigest()
    current = act.versions.filter(status="active").order_by("-valid_from").first()
    now = timezone.now()
    if current and current.text_hash == text_hash:
        current.checked_at = now
        current.save(update_fields=["checked_at"])
        return current, None
    parsed = parse_articles(text)
    if not parsed:
        raise ValueError("Matndan moddalar topilmadi")
    start = valid_from or timezone.localdate()
    version = ActVersion.objects.create(act=act, label=label or f"{start:%d.%m.%Y} tahriri", valid_from=start,
                                        source_url=source_url or act.source_url, text_hash=text_hash, checked_at=now)
    for i, a in enumerate(parsed):
        Article.objects.create(version=version, act=act, article_no=a["article_no"], title=a["title"], text=a["text"],
                               lang=act.lang, order=i)
    build_chunks(version)
    change = None
    if current:
        current.valid_to = start
        current.status = "superseded"
        current.save(update_fields=["valid_to", "status"])
        old = {a.article_no: a.text for a in current.articles.all()}
        changed = [a["article_no"] for a in parsed if old.get(a["article_no"]) != a["text"]]
        changed += [no for no in old if no not in {a["article_no"] for a in parsed}]
        change = LawChange.objects.create(act=act, old_version=current, new_version=version, changed_articles=changed,
                                          summary=f"{len(changed)} ta moddada o'zgarish")
        process_change(change)
    return version, change


def process_change(change: LawChange) -> dict:
    """BR-14, RM-5: bog'liq javob, shablon va muddat qoidasi 'Qayta ko'rilmoqda'; obunachilarga xabar."""
    from app.models.cases import RuleVersion
    from app.models.documents import TemplateVersion
    from app.models.navigator import Citation, Message
    from app.services.dispatch import notify

    old_articles = Article.objects.filter(version=change.old_version, article_no__in=change.changed_articles) \
        if change.old_version else Article.objects.none()
    message_ids = set(Citation.objects.filter(article__in=old_articles).values_list("message_id", flat=True))
    Message.objects.filter(id__in=message_ids).update(confidence_level="under_review")
    tv_ids = [t.id for t in TemplateVersion.objects.filter(status="approved") if change.act_id in (t.law_act_ids or [])]
    TemplateVersion.objects.filter(id__in=tv_ids).update(status="under_review")
    rv = [r.id for r in RuleVersion.objects.filter(status="approved").select_related("rule")
          if r.act_id == change.act_id and (not r.article_no or r.article_no in change.changed_articles)]
    RuleVersion.objects.filter(id__in=rv).update(status="under_review")
    users = set(LawSubscription.objects.filter(act=change.act).values_list("user_id", flat=True))
    users |= set(LawSubscription.objects.filter(area=change.act.area, act__isnull=True).values_list("user_id", flat=True))
    users |= set(Message.objects.filter(id__in=message_ids).values_list("conversation__user_id", flat=True))
    from django.contrib.auth import get_user_model
    for user in get_user_model().objects.filter(id__in=users):
        notify(user, "law_change", f"Qonunchilikda o'zgarish: {change.act}",
               f"{change.summary}. Bog'liq javoblaringiz 'Qayta ko'rilmoqda' holatiga o'tdi — legal QA tekshiradi.",
               related=("LawChange", change.id))
    change.affected = {"messages": len(message_ids), "templates": tv_ids, "rules": rv, "subscribers": len(users)}
    change.processed_at = timezone.now()
    change.save(update_fields=["affected", "processed_at"])
    return change.affected


def fetch_url(url: str) -> str | None:
    """DS-4: kelishuvgacha faqat ochiq sahifalar; kuniga bir marta tekshiruv."""
    try:
        resp = httpx.get(url, timeout=20, headers={"User-Agent": "HuquqBor-legal-sync/1.0"}, follow_redirects=True)
        resp.raise_for_status()
        return resp.text
    except Exception as exc:
        log.warning("Lex.uz dan olib bo'lmadi %s: %s", url, exc)
        return None


def sync_all(max_age_hours: int = 24) -> dict:
    """NFR-03: har 24 soatda; demo aktlar (is_demo) tashqariga so'rov yubormaydi."""
    stats = {"checked": 0, "changed": 0, "failed": 0}
    cutoff = timezone.now() - timedelta(hours=max_age_hours)
    for act in LegalAct.objects.filter(is_demo=False).exclude(source_url=""):
        ver = act.versions.filter(status="active").first()
        if ver and ver.checked_at and ver.checked_at > cutoff:
            continue
        html = fetch_url(act.source_url)
        stats["checked"] += 1
        if html is None:
            stats["failed"] += 1
            continue
        try:
            _, change = import_act_text(act, html_to_text(html), source_url=act.source_url)
            stats["changed"] += 1 if change else 0
        except ValueError:
            stats["failed"] += 1
    return stats
