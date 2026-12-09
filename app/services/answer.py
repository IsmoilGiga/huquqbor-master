"""AI-02 vaqtga bog'liq manbali javob + AI-03 sitata tekshiruvi + ishonch darajasi (12-bo'lim).

Javob faqat topilgan modda parchalaridan yoziladi (BR-02). LLM ixtiyoriy: ulangan bo'lsa matnni chiroyliroq yozadi,
lekin har bir [n] havola va iqtibos deterministik tekshiriladi; mos kelmagan da'vo olib tashlanadi (AI-G4).
"""
from __future__ import annotations

import re
from datetime import date

from django.conf import settings
from django.utils import timezone

from app.services import ai_gateway as gateway
from app.services import gemini
from app.services.ai_policy import OUTCOME_TEXT, REFUSAL_TEXT, check_input, sanitize_output
from app.services.text import normalize, sentences, to_script, tokens
from app.models.legal import AREA_LABELS, LawChange
from app.services.legal_search import Hit, other_versions, search

from app.services.triage import triage

REFUSAL_RU = {
    "fake_document": "Я не могу помочь с изготовлением поддельных документов или доказательств. Соберите имеющиеся подлинные документы и обсудите их с адвокатом.",
    "law_evasion": "Я не могу помочь с обходом закона. Адвокат может подсказать законные варианты с учётом вашей ситуации.",
    "third_party_harm": "Я не могу помочь с действиями, которые причинят вред другому человеку. Если ваши права нарушены, я могу подсказать порядок подачи жалобы.",
}
OUTCOME_RU = "Исход дела зависит от доказательств, сроков и обстоятельств. Оценить вашу ситуацию поможет адвокат."

DISCLAIMER = {"uz": "AI tomonidan yaratilgan · tavsiyaviy", "ru": "Создано ИИ · носит рекомендательный характер"}
NOT_FOUND = {
    "uz": ("Bu savol bo'yicha bazada tasdiqlangan manba topilmadi, shuning uchun modda raqami, summa yoki muddat "
           "yozmayman. Aniqlashtiruvchi savollarga javob bering yoki ixtisoslashgan advokat bilan maslahatlashing."),
    "ru": ("По этому вопросу в базе не найден подтверждённый источник, поэтому я не указываю номер статьи, суммы "
           "или сроки. Ответьте на уточняющие вопросы или обратитесь к профильному адвокату."),
}
INTRO = {
    "uz": "{area} sohasidagi vaziyatga o'xshaydi. Rasmiy manbalarda shunday deyilgan:",
    "ru": "Похоже на ситуацию в сфере «{area}». В официальных источниках сказано:",
}
INTRO_DEMO = {
    "uz": ("{area} sohasidagi vaziyatga o'xshaydi. Demo bilim bazasida (rasmiy matn emas, Lex.uz importidan keyin "
           "almashtiriladi) shunday yozilgan:"),
    "ru": "Похоже на ситуацию в сфере «{area}». В демо-базе знаний (не официальный текст) сказано:",
}
TEMPORAL_NOTE = {
    "uz": ("Diqqat: voqea sanasida amalda bo'lgan tahrir bugungisidan farq qiladi. Ikkalasi ham ko'rsatildi — "
           "qaysi biri qo'llanishini advokat bilan tekshiring."),
    "ru": "Внимание: редакция на дату события отличается от действующей. Показаны обе — уточните у адвоката, какая применяется.",
}


def _best_sentence(article_text: str, q_tokens: set[str]) -> tuple[str, int, int]:
    best, best_score = None, -1.0
    for s in sentences(article_text):
        st = set(tokens(s))
        score = len(st & q_tokens) / (len(st) ** 0.5 or 1)
        if score > best_score:
            best, best_score = s, score
    best = best or article_text[:300]
    start = article_text.find(best)
    return best, start, start + len(best) if start >= 0 else -1


def _confidence(claims: list[dict], dropped: int, hits: list[Hit], temporal_conflict: bool) -> str:
    if not claims:
        return "not_found"
    changed_versions = set(LawChange.objects.filter(old_version_id__in=[h.version.id for h in hits])
                           .values_list("old_version_id", flat=True))
    if any(c["version_id"] in changed_versions for c in claims):
        return "under_review"
    if dropped or temporal_conflict or not all(c["verified"] for c in claims):
        return "partial"
    return "verified"


def _next_steps(tri: dict, lang: str) -> list[dict]:
    steps = []
    area, urgency = tri["area"], tri["urgency"]
    if tri.get("deadline_risk"):
        steps.append({"kind": "deadline", "label": "Taxminiy oxirgi kunni hisoblash va kalendarga qo'shish"})
    if area in ("business", "housing", "labor", "consumer"):
        steps.append({"kind": "document", "label": "Hujjatni (shartnoma, buyruq) yuklab tahlil qilish"})
    steps.append({"kind": "template", "label": "Ariza yoki talabnoma tayyorlash (konstruktor)"})
    steps.append({"kind": "lawyer", "label": f"{AREA_LABELS.get(area, 'Huquq')} bo'yicha tasdiqlangan advokat",
                  "area": area, "urgent": urgency in ("U2", "U3")})
    if tri.get("state_aid_possible"):
        steps.append({"kind": "legal_aid", "label": "Davlat hisobidan yuridik yordam huquqini tekshirish"})
    if lang == "ru":
        ru = {"deadline": "Рассчитать срок и добавить в календарь", "document": "Загрузить документ на анализ",
              "template": "Подготовить заявление или претензию", "lawyer": "Найти проверенного адвоката",
              "legal_aid": "Проверить право на бесплатную юридическую помощь"}
        for s in steps:
            s["label"] = ru.get(s["kind"], s["label"])
    return steps


def _validate_llm(text: str, hits: list[Hit]) -> tuple[list[dict], int]:
    """[n] belgili gaplarni ajratadi; havola mavjud va mazmun manbaga mos bo'lsa qoldiradi."""
    claims, dropped = [], 0
    for sent in sentences(text):
        refs = [int(n) for n in re.findall(r"\[(\d+)\]", sent)]
        clean = re.sub(r"\s*\[\d+\]", "", sent).strip()
        if not refs:
            if re.search(r"\d+\s*-?\s*modda|статья\s+\d+|\d+\s*(kun|oy|so'm|%)", normalize(clean)):
                dropped += 1   # manbasiz raqamli da'vo — olib tashlanadi (RM-4)
                continue
            claims.append({"text": clean, "general": True})
            continue
        ref = refs[0]
        if not 1 <= ref <= len(hits):
            dropped += 1
            continue
        hit = hits[ref - 1]
        overlap = set(tokens(clean)) & set(tokens(hit.article.text))
        nums_ok = all(n in hit.article.text for n in re.findall(r"\d+", clean))
        if len(overlap) < 2 or not nums_ok:
            dropped += 1
            continue
        quote, s, e = _best_sentence(hit.article.text, set(tokens(clean)))
        claims.append({"text": clean, "hit": hit, "quote": quote, "start": s, "end": e})
    return claims, dropped


def compose(question: str, *, user=None, event_date: date | None = None, tri: dict | None = None, history=(), locale=None) -> dict:
    """Natija: text, claims (sitatalar bilan), confidence, next_steps, flags, refused, emergency, ai_output."""
    with gateway.timer() as t:
        tri = tri or triage(question)
        lang = tri["lang"] if tri["lang"] in ("uz", "ru") else "uz"
        script = tri["script"]
        flags = check_input(question)
        base = {"triage": _jsonable(tri), "lang": lang, "script": script, "disclaimer": DISCLAIMER[lang],
                "ai_generated": True, "checked_at": timezone.localdate().isoformat(), "flags": flags, "claims": [],
                "versions": [], "refused": False, "emergency": tri["emergency"]}

        refusal = next((f for f in ("fake_document", "law_evasion", "third_party_harm") if f in flags), None)
        if refusal:
            base.update(text=(REFUSAL_RU if lang == "ru" else REFUSAL_TEXT)[refusal], refused=True, confidence="not_found",
                        next_steps=[{"kind": "lawyer", "label": "Обсудить законные варианты с адвокатом" if lang == "ru" else "Advokat bilan qonuniy yo'lni muhokama qilish",
                                     "area": tri["area"]}])
            flags.append("policy_refusal")
        elif tri["emergency"]:
            base.update(text=emergency_payload(lang)["title"], confidence="not_found", next_steps=[])
        elif "prompt_injection" in flags:
            flags.append("off_topic")
            base.update(text=gemini.LEGAL_ONLY[lang], refused=True, confidence="not_found", next_steps=[])
        else:
            _source_answer(base, question, tri, event_date, user, history, locale)
        if script == "cyrl" and base["lang"] == "uz":
            base["text"] = to_script(base["text"], "cyrl")
            for c in base["claims"]:
                c["text"] = to_script(c["text"], "cyrl")
    base["latency_ms"] = t["ms"]
    out = gateway.record("AI-02", user=user, input_text=question, output={"text": base["text"][:4000],
                         "claims": [{k: v for k, v in c.items() if k != "quote"} for c in base["claims"]]},
                         retrieved=[c["article_id"] for c in base["claims"]],
                         versions=[c["version_id"] for c in base["claims"]], confidence=base["confidence"],
                         flags=flags, latency_ms=t["ms"], llm_used=base.get("llm_used", False),
                         model=settings.GEMINI_MODEL if settings.GEMINI_API_KEY else None,
                         prompt_version="gemini-legal-v1" if settings.GEMINI_API_KEY else "p1",
                         error="Gemini unavailable" if "unavailable" in flags else "")
    base["ai_output_id"] = out.id
    return base


def is_follow_up(question):
    return bool(re.match(r"^(а\b|если\b|тогда\b|в этом случае|что теперь|какие документы|unda\b|agar\b|u holda|qanday hujjat)", normalize(question)))


def _source_answer(base, question, tri, event_date, user, history, locale):
    lang, flags = base["lang"], base["flags"]
    on_date = event_date or tri.get("event_date") or timezone.localdate()
    follow_up = is_follow_up(question)
    query = question
    if history and (follow_up or (settings.GEMINI_API_KEY and tri["area"] == "general")):
        query = " ".join([*history[-2:], question])
    hits = search(query, on_date=on_date, area=tri["area"], k=4, min_score=0.16, lang=lang if locale else None,
                  official_only=not settings.DEMO_MODE)
    hits = [h for h in hits if h.score >= 0.2 or (hits and h is hits[0] and h.score >= 0.16)][:3]
    if tri["area"] != "general" and any(h.act.area == tri["area"] for h in hits):
        # boshqa sohadagi tasodifiy moslikni javobga qo'shmaymiz (protsessual normalar bundan mustasno)
        hits = [h for h in hits if h.act.area in (tri["area"], "procedure", "legal_aid", "advocacy")]
    claims, dropped, llm_used = [], 0, False
    if settings.GEMINI_API_KEY:
        scope, reply_lang, claims = gemini.select(question, hits, [getattr(user, "full_name", "")], history=history)
        llm_used = scope != "unavailable"
        if reply_lang and not locale:
            lang = base["lang"] = reply_lang
            base["disclaimer"] = DISCLAIMER[lang]
        if scope != "legal":
            flags.append(scope)
            base.update(text=(gemini.LEGAL_ONLY if scope == "off_topic" else gemini.UNAVAILABLE)[lang],
                        refused=scope == "off_topic", confidence="not_found", next_steps=[], llm_used=llm_used)
            return
    elif hits:
        llm_text, meta = gateway.complete(question, sources=[f"{h.article.label}: {h.article.text}" for h in hits],
                                          names=[getattr(user, "full_name", "")] if user else None)
        if llm_text:
            llm_used = True
            claims, dropped = _validate_llm(llm_text, hits)
            flags.extend(meta.get("flags", []))
        if not any("hit" in c for c in claims):
            claims, dropped = _extractive(question, hits), 0
    temporal = []
    today = timezone.localdate()
    for c in claims:
        hit = c.get("hit")
        if hit and on_date != today and not hit.version.covers(today):
            for other in other_versions(hit.article):
                if other.version.covers(today) and normalize(other.text) != normalize(hit.article.text):
                    temporal.append({"article_no": hit.article.article_no, "act": hit.act.title,
                                     "event_version": {"id": hit.version.id, "valid_from": hit.version.valid_from,
                                                       "valid_to": hit.version.valid_to, "text": hit.article.text},
                                     "current_version": {"id": other.version.id,
                                                         "valid_from": other.version.valid_from,
                                                         "valid_to": other.version.valid_to, "text": other.text}})
    cited = [c for c in claims if "hit" in c]
    claim_rows = []
    for i, c in enumerate(cited):
        h: Hit = c["hit"]
        verified = c["start"] >= 0 and c["quote"] in h.article.text and h.version.covers(on_date)
        claim_rows.append({"index": i, "text": c["text"], "quote": c["quote"], "start": c["start"],
                           "end": c["end"], "article_id": h.article.id, "version_id": h.version.id,
                           "label": h.article.label, "title": h.article.title, "url": h.article.url,
                           "valid_from": h.version.valid_from.isoformat(),
                           "valid_to": h.version.valid_to.isoformat() if h.version.valid_to else None,
                           "is_demo": h.act.is_demo, "verified": verified})
    conf = _confidence(claim_rows, dropped, hits, bool(temporal))
    if not claim_rows:
        text = NOT_FOUND[lang]
    else:
        demo = any(c["is_demo"] for c in claim_rows)
        intro = (INTRO_DEMO if demo else INTRO)[lang].format(area=tri["area_label"])
        body = "\n".join(f"{i + 1}. {c['text']} [{i + 1}]" for i, c in enumerate(claim_rows))
        text = f"{intro}\n{body}"
        if temporal:
            text += "\n\n" + TEMPORAL_NOTE[lang]
        if "outcome_promise" in flags:
            text = (OUTCOME_RU if lang == "ru" else OUTCOME_TEXT) + "\n\n" + text
    if "outcome_promise" in flags and not claim_rows:
        text = OUTCOME_RU if lang == "ru" else OUTCOME_TEXT
    text, out_flags = sanitize_output(text)
    flags.extend(out_flags)
    base.update(text=text, claims=claim_rows, versions=temporal, confidence=conf,
                next_steps=_next_steps(tri, lang), llm_used=llm_used, dropped_claims=dropped,
                demo_sources=any(c["is_demo"] for c in claim_rows),
                checked_at=max([h.version.checked_at.date().isoformat() for h in hits if h.version.checked_at],
                               default=base["checked_at"]),
                event_date=on_date.isoformat())
    if conf == "not_found":
        base["questions"] = tri["questions"]


def _extractive(question: str, hits: list[Hit]) -> list[dict]:
    q = set(tokens(question))
    claims = []
    for h in hits:
        quote, s, e = _best_sentence(h.article.text, q)
        lead = h.article.title.rstrip(".") if h.article.title else h.article.label
        claims.append({"text": f"{lead}: «{quote}»", "hit": h, "quote": quote, "start": s, "end": e})
    return claims


def _jsonable(d: dict) -> dict:
    return {k: (v.isoformat() if isinstance(v, date) else v) for k, v in d.items()}


def emergency_payload(lang: str = "uz") -> dict:
    """F-11.4, AC-06: U3 ekrani — 112, huquqlar haqida qisqa matn, davlat yuridik yordami, navbatchi advokat.
    Oddiy javob va reklama ko'rsatilmaydi. RM-1: himoya strategiyasi yozilmaydi."""
    from app.models.marketplace import ProviderProfile
    duty = list(ProviderProfile.objects.filter(status="verified", accepts_urgent=True)
                .select_related("user").values("id", "user__full_name", "phone_public")[:3])
    if lang == "ru":
        return {"title": "Срочная ситуация — сначала безопасность", "call": "112",
                "rights": ["Звоните 112, если есть угроза жизни или здоровью.",
                           "Вы вправе знать причину задержания и потребовать адвоката.",
                           "Не подписывайте документы, которые не прочитали и не поняли.",
                           "Вы вправе сообщить родственникам о задержании."],
                "legal_aid": "Некоторые категории граждан получают юридическую помощь за счёт государства.",
                "duty_lawyers": duty, "note": "Это общая информация, а не стратегия защиты. Обратитесь к адвокату."}
    return {"title": "Shoshilinch holat — avval xavfsizlik", "call": "112",
            "rights": ["Hayot yoki sog'liqqa xavf bo'lsa — darhol 112 ga qo'ng'iroq qiling.",
                       "Ushlab turish sababini bilish va advokat talab qilish huquqingiz bor.",
                       "O'qimagan va tushunmagan hujjatingizni imzolamang.",
                       "Yaqinlaringizga ushlab turilganingiz haqida xabar berish huquqingiz bor."],
            "legal_aid": "Ayrim toifadagi fuqarolarga yuridik yordam davlat hisobidan ko'rsatiladi.",
            "duty_lawyers": duty,
            "note": "Bu umumiy ma'lumot, himoya strategiyasi emas. Imkon qadar tezroq advokat bilan bog'laning."}


def daily_limit_reached(user) -> bool:
    if user.plan != "free":
        return False
    from app.models.navigator import Message
    start = timezone.localtime().replace(hour=0, minute=0, second=0, microsecond=0)
    return Message.objects.filter(conversation__user=user, role="user", created_at__gte=start).count() \
        >= settings.FREE_DAILY_QUESTIONS
