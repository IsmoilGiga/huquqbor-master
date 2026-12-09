"""AI-11 intake brief, AI-15 konsultatsiya xulosasi, AI-17 advokat ko-piloti, AI-10 xronologiya."""
from __future__ import annotations

import re
from datetime import date

from app.services import ai_gateway as gateway
from app.services.text import normalize, sentences, tokens
from app.models.legal import AREA_LABELS

DATE_RE = re.compile(r"\b(\d{1,2}[./]\d{1,2}[./]\d{2,4}|\d{1,2}-(?:yanvar|fevral|mart|aprel|may|iyun|iyul|avgust|sentabr|"
                     r"oktabr|noyabr|dekabr)\w*|\d{4}-yil\w*|kecha|bugun|o'tgan\s+(?:hafta|oy))", re.I)


def timeline_from_texts(texts: list[str]) -> list[dict]:
    """AI-10: voqealar vaqt chizig'i (sana topilgan gaplar) — natija bashorati yo'q."""
    events = []
    for t in texts:
        for s in sentences(t):
            m = DATE_RE.search(s)
            if m:
                events.append({"when": m.group(0), "event": s[:240]})
    return events[:20]


def build_brief(user, conversation, files) -> dict:
    """1 bet: masala, faktlar, xronologiya, hujjatlar, mijoz savollari, ochiq nuqtalar; har da'vo manbaga."""
    user_msgs = list(conversation.messages.filter(role="user").values_list("text", flat=True)) if conversation else []
    answers = list(conversation.messages.filter(role="assistant").prefetch_related("citations__article__act")) \
        if conversation else []
    facts, questions = [], []
    for t in user_msgs:
        for s in sentences(t):
            (questions if s.strip().endswith("?") else facts).append(s.strip())
    tri = conversation.triage if conversation else {}
    sources = []
    for msg in answers:
        for c in msg.citations.all():
            sources.append({"label": c.article.label, "quote": c.quote[:200], "url": c.article.url,
                            "is_demo": c.article.act.is_demo})
    content = {
        "masala": f"{AREA_LABELS.get(getattr(conversation, 'area', 'general'), 'Huquqiy')} masalasi"
                  + (f" · shoshilinchlik {conversation.urgency}" if conversation else ""),
        "faktlar": facts[:8],
        "xronologiya": timeline_from_texts(user_msgs),
        "hujjatlar": [{"id": d.id, "title": d.title, "kind": d.get_kind_display()} for d in files],
        "savollar": questions[:6],
        "ochiq_nuqtalar": tri.get("questions", [])[:4] if isinstance(tri, dict) else [],
        "manbalar": sources[:6],
        "event_date": conversation.event_date.isoformat() if conversation and conversation.event_date else None,
        "eslatma": "Brief AI yordamida tuzildi; faktlarni mijoz tasdiqlagan. Huquqiy xulosa emas.",
    }
    gateway.record("AI-11", user=user, input_text=" ".join(user_msgs)[:3000],
                   output={"facts": len(content["faktlar"]), "docs": len(files)})
    return content


TASK_PATTERNS = [r"(talabnoma|ariza|shikoyat|da'vo)\s+(yubor|yoz|tayyorla|ber)", r"(hujjat|nusxa|chek|dalil)\w*\s+(yig'|to'pla|olib\s+kel)",
                 r"(sudga|ish\s+beruvchiga|sotuvchiga|uy\s+egasiga)\s+\w+", r"muddat", r"(qo'ng'iroq|uchrash)"]


def draft_summary(*, chat: list[str], lawyer_notes: str, transcript: str, area: str, user=None) -> dict:
    """AI-15: xulosa qoralamasi. Advokat tahrirlaydi va tasdiqlaydi (SR-10)."""
    corpus = "\n".join([lawyer_notes, transcript, *chat])
    llm_text, meta = gateway.complete(
        "Quyidagi konsultatsiya yozuvlari asosida mijoz uchun qisqa xulosa va harakat rejasi tuzing "
        "(3–5 band, har birida muddat bo'lsa ko'rsating). Natija va'da qilmang.\n\n" + corpus[:6000])
    plan = []
    for s in sentences(corpus):
        n = normalize(s)
        if any(re.search(p, n) for p in TASK_PATTERNS):
            plan.append({"title": s.strip()[:200], "done": False})
    if not plan:
        plan = [{"title": "Advokat tavsiyasi bo'yicha hujjatlarni tayyorlash", "done": False}]
    text = llm_text or (
        f"KONSULTATSIYA XULOSASI ({AREA_LABELS.get(area, area)})\n\n"
        f"Muhokama qilingan masala: {(lawyer_notes or (chat[0] if chat else '')).strip()[:500]}\n\n"
        "Tavsiya etilgan harakatlar:\n" + "\n".join(f"{i + 1}) {p['title']}" for i, p in enumerate(plan[:5])) +
        "\n\nEslatma: xulosa advokat tasdig'idan keyin kuchga ega; natija kafolatlanmaydi.")
    out = gateway.record("AI-15", user=user, input_text=corpus[:4000], output={"text": text[:3000]},
                         llm_used=bool(llm_text))
    return {"text": text, "plan": plan[:6], "ai_output_id": out.id}


def copilot(task: str, text: str, *, user=None) -> dict:
    """AI-17: qoralama, manba qidiruvi, sitata tekshiruvi. Advokat nomidan hech narsa yuborilmaydi."""
    from app.services.legal_search import article_text_contains, search
    if task == "search":
        hits = search(text, k=6)
        result = {"results": [h.as_dict() for h in hits]}
    elif task == "check":
        refs = re.findall(r"(\d+)\s*-\s*modda", normalize(text))
        quotes = re.findall(r"[«\"]([^»\"]{15,300})[»\"]", text)
        checks = []
        hits = search(text, k=10, min_score=0.05)
        for q in quotes:
            ok = next((h for h in hits if article_text_contains(h.article, q)), None)
            checks.append({"quote": q, "found": bool(ok), "label": ok.article.label if ok else None})
        for r in refs:
            exists = any(h.article.article_no == r for h in hits)
            checks.append({"article_no": r, "found": exists})
        result = {"checks": checks, "note": "Topilmagan iqtibos yoki moddani qayta tekshiring."}
    else:
        hits = search(text, k=3)
        llm_text, _ = gateway.complete("Advokat uchun qisqa hujjat qoralamasi tayyorlang:\n" + text,
                                       sources=[h.article.text for h in hits])
        result = {"draft": llm_text or (
            "QORALAMA\n\n" + text.strip() + "\n\nHuquqiy asos (tekshiring):\n" +
            "\n".join(f"— {h.article.label}: {h.article.title}" for h in hits) +
            "\n\n[Advokat tahrirlaydi va o'z nomidan yuboradi]"),
            "sources": [h.as_dict() for h in hits]}
    gateway.record("AI-17", user=user, input_text=text[:3000], output={"task": task})
    result["disclaimer"] = "Ko-pilot qoralamasi. Advokat tekshiradi; tizim advokat nomidan hech narsa yubormaydi."
    return result


def tokens_overlap(a: str, b: str) -> float:
    ta, tb = set(tokens(a)), set(tokens(b))
    return len(ta & tb) / (len(ta | tb) or 1)


def today() -> date:
    return date.today()
