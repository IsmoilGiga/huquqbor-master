"""F-3.2, AI-02: vaqtga bog'liq gibrid qidiruv — BM25 + vektor (xeshlangan atamalar), lotin va kirillda (AC-35).

Production: pgvector + OpenSearch (AS-03). Bu modul ularsiz ham ishlaydi va xuddi shu interfeysni beradi.
"""
from __future__ import annotations

import bisect
import hashlib
import math
import threading
from collections import Counter
from dataclasses import dataclass
from datetime import date

from django.core.cache import cache
from django.utils import timezone

from app.services.text import normalize, tokens

DIM = 384
_lock = threading.Lock()
_index = {"version": None, "docs": []}
# Huquqiy tezaurus: so'zlashuv → qonun atamasi va ruscha → o'zbekcha (qidiruv kengaytmasi, F-3.2).
# Kalit — so'z o'zagi (token shu bilan boshlansa), qiymat — qo'shiladigan atamalar.
SYNONYMS = {
    "ishdan": "bo'shatish mehnat shartnoma", "bo'shat": "ishdan mehnat shartnoma bekor", "oylik": "ish haqi",
    "maosh": "ish haqi", "ijara": "ijarachi ijaraga", "kvartira": "turar joy uy-joy", "egas": "ijaraga beruvchi",
    "chiqib": "chiqarib yuborish", "ajrash": "nikoh bekor", "aliment": "aliment ta'minlash", "qaytar": "qaytarish",
    "telefon": "tovar", "televizor": "tovar", "brak": "nuqson sifatsiz", "buzil": "nuqson sifatsiz", "bo'lin": "taqsimlanadi", "ushlab": "ushlab turilgan",
    "jarima": "neustoyka penya", "hamkor": "shartnoma tomon", "depozit": "garov puli", "bepul": "davlat hisobidan",
    "kechik": "kechiktirish", "onlayn": "masofadan onlayn", "uy$": "turar joy", "bola": "farzand voyaga yetmagan",
    "farzand": "bola", "do'kon": "sotuvchi savdo tovar", "kiyim": "tovar", "yoqma": "sababsiz", "sotib": "tovar", "eri$": "er xotin", "erim$": "er xotin", "xotinim$": "er xotin", "kontragent": "shartnoma tomon majburiyat",
    # ruscha (kirill) → o'zbekcha
    "увол": "bo'shatish ishdan mehnat shartnoma", "предупрежд": "ogohlantirish", "зарплат": "ish haqi",
    "работодат": "ish beruvchi", "развод": "nikoh bekor", "алимент": "aliment", "аренд": "ijara ijarachi",
    "квартир": "turar joy ijara", "залог": "garov puli", "депозит": "garov puli", "товар": "tovar",
    "возврат": "qaytarish", "вернут": "qaytarish", "брак": "nuqson sifatsiz", "некачеств": "sifatsiz nuqson",
    "гарант": "kafolat", "суд": "sud", "апелляц": "apellyatsiya", "задерж": "ushlab turilgan", "адвокат": "advokat himoyachi",
    "договор": "shartnoma", "неустойк": "neustoyka", "претенз": "talabnoma", "срок": "muddat", "испытат": "sinov muddati",
    "коммунал": "kommunal", "выселя": "chiqarib yuborish", "уведом": "ogohlantirish", "компенсац": "kompensatsiya",
    "отпуск": "ta'til",
}
_SYN = [(k, tokens(v, keep_stop=True)) for k, v in SYNONYMS.items()]


def _variants(t: str, vocab: list[str]) -> list[str]:
    """Agglyutinativ shakllar: 'pul' ~ 'puli', 'qaytarma' ~ 'qaytarish' (lug'atdan prefiks bo'yicha, bisect)."""
    if len(t) < 3 or t.startswith("~") or not vocab:
        return []
    p = t if len(t) <= 4 else t[: max(4, len(t) - 2)]
    i, out = bisect.bisect_left(vocab, p), []
    while i < len(vocab) and vocab[i].startswith(p) and len(out) < 8:
        v = vocab[i]
        if v != t and (len(v) - len(t) <= 2 if len(t) <= 4 else abs(len(v) - len(t)) <= 3):
            out.append(v)
        i += 1
    return out


def _expand(query: str, vocab: list[str] | None = None) -> tuple[list[str], list[set[str]]]:
    """So'rov tokenlari + har bir asl token uchun 'qamrov guruhi' (o'zi, shakllari, prefiksi va sinonimlari)."""
    base = [t for t in tokens(query) if not t.isdigit()]
    q, groups = list(base), []
    for t in base:
        group = {t}
        forms = _variants(t, vocab or [])
        group.update(forms)
        q.extend(forms)
        if len(t) >= 9:
            group.add("~" + t[:7])
        for key, extra in _SYN:
            exact = key.endswith("$")
            if (t == key[:-1]) if exact else (t.startswith(key) or (len(t) >= 5 and key.startswith(t) and len(key) - len(t) <= 2)):
                q.extend(extra)
                group.update(extra)
                group.update("~" + e[:7] for e in extra if len(e) >= 9)
        groups.append(group)
    return q, groups


def _feats(toks: list[str]) -> list[str]:
    """Uzun so'zlar uchun 7 harfli prefiks belgisi: 'ogohlantirmasdan' ~ 'ogohlantirishi'."""
    return toks + ["~" + t[:7] for t in toks if len(t) >= 9]


def _vector(toks: list[str]) -> list[float]:
    vec = [0.0] * DIM
    feats = toks + [f"{a}_{b}" for a, b in zip(toks, toks[1:])]
    for f in feats:
        h = int(hashlib.md5(f.encode()).hexdigest(), 16)
        vec[h % DIM] += 1.0 if (h >> 9) & 1 else -1.0
    norm = math.sqrt(sum(v * v for v in vec)) or 1.0
    return [round(v / norm, 5) for v in vec]


def chunk_payload(text: str, title: str = "") -> tuple[dict, list[float]]:
    toks = tokens(f"{title} {text}")
    return dict(Counter(_feats(toks))), _vector(toks)


def bump_index():
    cache.set("legal_index_version", (cache.get("legal_index_version") or 0) + 1, None)


def _load():
    from app.models.legal import Chunk
    version = cache.get("legal_index_version") or 0
    if _index["version"] == version and _index["docs"]:
        return _index
    with _lock:
        rows = Chunk.objects.select_related("article", "version", "article__act").all()
        docs = []
        for ch in rows:
            docs.append({"chunk": ch, "terms": ch.terms, "len": sum(ch.terms.values()) or 1, "vec": ch.vector,
                         "title": set(_feats(tokens(ch.article.title)))})
        df = Counter()
        for d in docs:
            df.update(d["terms"].keys())
        _index.update(version=version, docs=docs, df=df, n=len(docs), vocab=sorted(t for t in df if not t.startswith("~")),
                      avgdl=(sum(d["len"] for d in docs) / len(docs)) if docs else 1.0)
    return _index


@dataclass
class Hit:
    article: object
    version: object
    act: object
    score: float
    bm25: float
    cosine: float

    def as_dict(self) -> dict:
        a = self.article
        return {"article_id": a.id, "version_id": self.version.id, "act_id": self.act.id, "label": a.label,
                "article_no": a.article_no, "title": a.title, "text": a.text, "url": a.url, "lang": a.lang,
                "valid_from": self.version.valid_from, "valid_to": self.version.valid_to, "area": self.act.area,
                "is_demo": self.act.is_demo, "is_official": self.act.is_official, "score": round(self.score, 4),
                "checked_at": self.version.checked_at}


def search(query: str, *, on_date: date | None = None, lang: str | None = None, area: str | None = None,
           k: int = 6, min_score: float = 0.12, official_only: bool = False) -> list[Hit]:
    """on_date berilsa — faqat shu sanada amalda bo'lgan tahrirlar (vaqtga bog'liq RAG, FB-09)."""
    idx = _load()
    if not idx["docs"]:
        return []
    q, groups = _expand(query, idx.get("vocab"))
    if not q:
        return []
    qvec = _vector(q)
    q = _feats(q)
    k1, b = 1.5, 0.75
    results = []
    effective_date = on_date or timezone.localdate()
    for d in idx["docs"]:
        ch = d["chunk"]
        ver = ch.version
        if official_only and (ch.article.act.is_demo or not ch.article.act.is_official):
            continue
        if not ver.covers(effective_date):
            continue
        if on_date is None and ver.status != "active":
            continue
        if lang and ch.article.lang != lang:
            continue
        bm = 0.0
        for t in set(q):
            tf = d["terms"].get(t, 0)
            if not tf:
                continue
            idf = math.log(1 + (idx["n"] - idx["df"][t] + 0.5) / (idx["df"][t] + 0.5))
            bm += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * d["len"] / idx["avgdl"]))
        cos = sum(x * y for x, y in zip(qvec, d["vec"])) if d["vec"] else 0.0
        if bm <= 0 and cos < 0.2:
            continue
        # qamrov: asl so'rov so'zlarining qancha qismi (sinonim/prefiks bilan) shu moddada bor
        covered = sum(1 for g in groups if any(x in d["terms"] for x in g))
        cov = covered / len(groups) if groups else 0.0
        weak = (covered <= 1 and len(groups) >= 2) or cov < 0.25
        title_cov = sum(1 for g in groups if g & d["title"]) / len(groups) if groups else 0.0
        results.append((ch, bm, cos, weak, title_cov))
    if not results:
        return []
    max_bm = max(r[1] for r in results) or 1.0
    hits = []
    for ch, bm, cos, weak, title_cov in results:
        # modda sarlavhasidagi moslik — mavzu aniqroq (masalan, "murojaat muddati")
        score = 0.7 * (bm / max_bm) * min(1.0, bm / 2.5) + 0.3 * max(cos, 0) + 0.4 * title_cov
        if weak:
            # so'rovning faqat bitta umumiy so'zi mos — manba sifatida ishonchsiz (RM-4: "manba topilmadi")
            score = min(score * 0.2, 0.15)
        elif area and area != "general":
            score *= 1.25 if ch.article.act.area == area else 0.6
        if score >= min_score:
            hits.append(Hit(ch.article, ch.version, ch.article.act, score, bm, cos))
    hits.sort(key=lambda h: h.score, reverse=True)
    seen, unique = set(), []
    for h in hits:
        if h.article.id in seen:
            continue
        seen.add(h.article.id)
        unique.append(h)
    return unique[:k]


def other_versions(article) -> list:
    """AC-04: shu moddaning boshqa tahrirlari (voqea sanasidagi va bugungi farq qilsa — ikkalasi ko'rsatiladi)."""
    from app.models.legal import Article
    return list(Article.objects.filter(act=article.act, article_no=article.article_no)
                .exclude(pk=article.pk).select_related("version").order_by("-version__valid_from"))


def article_text_contains(article, quote: str) -> bool:
    return normalize(quote).strip(" .") in normalize(article.text)
