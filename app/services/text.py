"""Matn yordamchilari: lotin↔kirill transliteratsiya (F-1.3, NFR-11), normallashtirish, tokenlash va oddiy o'zak ajratish."""
from __future__ import annotations

import re
import unicodedata

APOSTROPHES = "ʻʼ’‘`´ʹ′"
_CYR_TO_LAT = {
    "а": "a", "б": "b", "в": "v", "г": "g", "д": "d", "е": "e", "ё": "yo", "ж": "j", "з": "z", "и": "i",
    "й": "y", "к": "k", "л": "l", "м": "m", "н": "n", "о": "o", "п": "p", "р": "r", "с": "s", "т": "t",
    "у": "u", "ф": "f", "х": "x", "ц": "ts", "ч": "ch", "ш": "sh", "щ": "sh", "ъ": "'", "ы": "i", "ь": "",
    "э": "e", "ю": "yu", "я": "ya", "ў": "o'", "қ": "q", "ғ": "g'", "ҳ": "h",
}
_UZ_CYR_LETTERS = set("ўқғҳЎҚҒҲ")
_RU_ONLY = set("ыщьЫЩЬ")


def normalize_apostrophes(text: str) -> str:
    for ch in APOSTROPHES:
        text = text.replace(ch, "'")
    return text


def detect_script(text: str) -> str:
    """'cyrl' yoki 'latn'."""
    cyr = sum(1 for ch in text if "Ѐ" <= ch <= "ӿ")
    lat = sum(1 for ch in text if ch.isascii() and ch.isalpha())
    return "cyrl" if cyr > lat else "latn"


_RU_WORDS = {"и", "в", "во", "не", "что", "как", "это", "на", "по", "меня", "мне", "мой", "моя", "мои", "без", "у", "я",
             "он", "она", "они", "мы", "вы", "ли", "можно", "нужно", "есть", "нет", "если", "когда", "где", "сколько", "почему",
             "или", "за", "из", "от", "до", "для", "при", "уже", "еще", "ещё", "был", "была", "были", "делать", "могу", "можно"}
_UZ_WORDS = {"мен", "мени", "менга", "нима", "учун", "бу", "ва", "бор", "йўқ", "керак", "қандай", "қачон", "қаерга", "уни",
             "биз", "сиз", "улар", "эмас", "билан", "агар", "лекин", "ҳам"}
_RU_ENDINGS = ("ться", "тся", "ется", "ает", "яет", "ого", "его", "ому", "ыми", "ими", "ость", "ение", "ание", "ия", "ие",
               "ую", "юю", "ой", "ый", "ий", "ала", "ила", "ела", "али", "или", "ли")
_UZ_ENDINGS = ("лар", "ларни", "ларга", "дан", "ган", "ди", "ни", "га", "да", "моқда", "япти", "ишди", "ишяпти", "миз",
               "нинг", "лик")


def detect_lang(text: str) -> str:
    """'uz' yoki 'ru'. O'zbek kirill harflari (ў қ ғ ҳ) — o'zbekcha; aks holda kirill matnda so'z va qo'shimchalar
    bo'yicha ball hisoblanadi (ruscha matn noto'g'ri transliteratsiya qilinmasligi uchun)."""
    if any(ch in _UZ_CYR_LETTERS for ch in text):
        return "uz"
    if detect_script(text) != "cyrl":
        return "uz"
    words = re.findall(r"[а-яё]+", text.lower())
    if not words:
        return "uz"
    ru = sum(2 for w in words if w in _RU_WORDS) + sum(1 for w in words if len(w) > 3 and w.endswith(_RU_ENDINGS))
    uz = sum(2 for w in words if w in _UZ_WORDS) + sum(1 for w in words if len(w) > 3 and w.endswith(_UZ_ENDINGS))
    if any(ch in _RU_ONLY for ch in text):
        ru += 2
    return "ru" if ru > uz else "uz"


def cyr_to_lat(text: str) -> str:
    out = []
    for i, ch in enumerate(text):
        low = ch.lower()
        if low == "е":
            prev = text[i - 1] if i else " "
            rep = "ye" if (not prev.isalpha() or prev.lower() in "аеёиоуэюяўъь") else "e"
        elif low == "ц":
            prev = text[i - 1] if i else " "
            rep = "s" if not prev.isalpha() else "ts"
        else:
            rep = _CYR_TO_LAT.get(low)
        if rep is None:
            out.append(ch)
        elif ch.isupper() and rep:
            out.append(rep[0].upper() + rep[1:])
        else:
            out.append(rep)
    return "".join(out)


_LAT_DIGRAPHS = [("o'", "ў"), ("g'", "ғ"), ("sh", "ш"), ("ch", "ч"), ("yo", "ё"), ("yu", "ю"), ("ya", "я"), ("ye", "е"),
                 ("ts", "ц")]
_LAT_SINGLE = {"a": "а", "b": "б", "d": "д", "e": "е", "f": "ф", "g": "г", "h": "ҳ", "i": "и", "j": "ж", "k": "к",
               "l": "л", "m": "м", "n": "н", "o": "о", "p": "п", "q": "қ", "r": "р", "s": "с", "t": "т", "u": "у",
               "v": "в", "x": "х", "y": "й", "z": "з", "'": "ъ", "c": "с", "w": "в"}


_KEEP_LITERAL = re.compile(
    r"«[^»]*»|https?://\S+|[\w.+-]+@[\w.-]+|(?:[\w-]+\.)+(?:uz|UZ|com|org|net|pdf|docx)\b|"
    r"\b(?:HuquqBor|Gemini|Google|Meet|OneID|Telegram|SMS|PDF|DOCX|ID|URL|API|QR|U[0-3])"
    r"(?=\b|ga\b|da\b|dan\b|ning\b|ni\b)"
)


def lat_to_cyr(text: str) -> str:
    return "".join(part if i % 2 else _latin_fragment(part)
                   for i, part in enumerate(re.split(f"({_KEEP_LITERAL.pattern})", text)))


def _latin_fragment(text: str) -> str:
    """O'zbek lotin → kirill (F-1.3). Ruscha so'zlar va raqamlar o'zgarmaydi."""
    text = normalize_apostrophes(text)
    out = []
    i = 0
    while i < len(text):
        ch = text[i]
        if ch == "'" and (not i or not text[i-1].isalpha() or not text[i+1:i+2].isalpha()):
            out.append(ch)
            i += 1
            continue
        if not ch.isascii() or not (ch.isalpha() or ch == "'"):
            out.append(ch)
            i += 1
            continue
        pair = text[i:i + 2]
        lowpair = pair.lower()
        matched = False
        for lat, cyr in _LAT_DIGRAPHS:
            if lat == "yo" and text[i+2:i+3] == "'":
                continue
            if lat == "ts" and not text[i+2:i+6].lower().startswith(("iy", "ion", "enzi", "entr", "ent", "ikl", "ess")):
                continue
            if lowpair == lat:
                rep = cyr
                if lat == "ye" and i > 0 and text[i - 1].isalpha():
                    rep = "е"
                out.append(rep.upper() if ch.isupper() else rep)
                i += 2
                matched = True
                break
        if matched:
            continue
        low = ch.lower()
        rep = _LAT_SINGLE.get(low, ch)
        if low == "e" and (i == 0 or not text[i - 1].isalpha()):
            rep = "э"
        out.append(rep.upper() if ch.isupper() else rep)
        i += 1
    return "".join(out)


def to_script(text: str, script: str) -> str:
    """Matnni so'ralgan yozuvga o'giradi (AC-35: kirill savolga kirill javob)."""
    if script == "cyrl" and detect_script(text) == "latn":
        return lat_to_cyr(text)
    if script == "latn" and detect_script(text) == "cyrl":
        return cyr_to_lat(text)
    return text


def normalize(text: str) -> str:
    """Qidiruv uchun: kichik harf, apostrof bir xil, o'zbek kirill → lotin."""
    text = unicodedata.normalize("NFC", text or "")
    text = normalize_apostrophes(text)
    if detect_script(text) == "cyrl" and detect_lang(text) == "uz":
        text = cyr_to_lat(text)
    return text.lower()


_TOKEN = re.compile(r"[a-zа-яёўқғҳ0-9']+", re.IGNORECASE)
_UZ_SUFFIXES = sorted([
    "larning", "laridan", "lariga", "larini", "larida", "laridagi", "ларнинг",
    "lari", "lar", "ning", "dagi", "dan", "ga", "ka", "qa", "da", "ni", "im", "ing", "imiz", "ingiz", "si", "i",
    "lik", "liq", "chi", "gan", "moqda", "yapti", "adi", "ydi", "di", "sh", "ish", "ishi", "ib",
], key=len, reverse=True)
_RU_SUFFIXES = sorted(["ами", "ями", "ого", "его", "ому", "ему", "ыми", "ими", "ая", "яя", "ое", "ее", "ые", "ие",
                       "ой", "ей", "ом", "ем", "ам", "ям", "ах", "ях", "ов", "ев", "ы", "и", "а", "я", "е", "у", "ю",
                       "ть", "ться", "ся"], key=len, reverse=True)
STOPWORDS = {
    "va", "bilan", "uchun", "bu", "shu", "u", "men", "meni", "menga", "mening", "biz", "siz", "ham", "esa", "lekin",
    "agar", "bo'lsa", "qanday", "nima", "nega", "qachon", "qayerda", "kim", "yoki", "emas", "bor", "yo'q", "edi",
    "bo'ladi", "kerak", "mumkin", "qilish", "qildi", "qiladi", "ekan", "deb", "dedi", "uni", "ular", "o'z", "har",
    "и", "в", "на", "не", "что", "как", "меня", "мне", "это", "по", "с", "к", "за", "от", "для", "или", "а", "но",
    # kam ma'noli fe'l va so'roq shakllari (qidiruvda shovqin)
    "olaman", "olsam", "olsa", "oldim", "oldik", "olgan", "olib", "olish", "bersa", "beraman", "qilsam", "qilaman", "qilsa", "bo'ladimi", "bo'lishi", "bo'lsam",
    "qancha", "necha", "qayerga", "nima qilay", "nimalar", "kerakmi", "mumkinmi", "shartmi", "bormi", "hozir", "bugun",
    "без", "делать", "можно", "нужно", "сколько", "куда", "мой", "моя", "мои", "был", "была",
}


def stem(token: str) -> str:
    if len(token) <= 4:
        return token
    suffixes = _RU_SUFFIXES if any("а" <= c <= "я" for c in token) else _UZ_SUFFIXES
    for suf in suffixes:
        if token.endswith(suf) and len(token) - len(suf) >= 3:
            return token[: -len(suf)]
    return token


def tokens(text: str, *, keep_stop: bool = False) -> list[str]:
    norm = normalize(text)
    out = []
    for tok in _TOKEN.findall(norm):
        tok = tok.strip("'")
        if not tok or (not keep_stop and tok in STOPWORDS):
            continue
        out.append(stem(tok))
    return out


def sentences(text: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+(?=[A-ZА-ЯЎҚҒҲ0-9«\"])", (text or "").strip())
    return [p.strip() for p in parts if p.strip()]
