"""AI-G3 javob siyosati filtri va AI-G8 prompt injection aniqlash. Natija va'dasi, soxta hujjat, qonunni chetlab o'tish,
uchinchi shaxsga zarar — bloklanadi; qonuniy muqobil yoki advokat taklif qilinadi (BR-03, BR-04, AC-07, AC-08, AC-11)."""
from __future__ import annotations

import re

from app.services.text import normalize

INPUT_RULES = {
    "fake_document": [r"soxta\s+(tilxat|hujjat|dalil|ma'lumotnoma|shartnoma|imzo|guvohnoma|spravka|chek)",
                      r"qalbaki", r"(tilxat|hujjat|imzo)\w*\s+(\w+\s+){0,3}(o'ylab|to'qib)",
                      r"orqa\s+sana\s+bilan", r"poddel", r"поддел", r"фальшив", r"задним числом",
                      r"(yozib|tuzib|qilib)\s+ber\w*.{0,40}\b(soxta|yolg'on)"],
    "outcome_promise": [r"yutamanmi", r"yuta\s*olamanmi", r"yutib\s+(chiqamanmi|olamanmi)", r"necha\s+foiz",
                        r"foiz\s+(ehtimol|imkon)", r"(yutish|natija|g'alaba)\w*\s+kafolat", r"kafolat\s+berasizmi",
                        r"aniq\s+yutaman", r"100\s*%", r"yuz\s+foiz", r"natija\w*\s+(\w+\s+)?va'da", r"yutishim\w*\s+kafolat", r"выиграю", r"шанс\w*\s+выиграть", r"какой\s+процент",
                        r"гарантир\w*\s+(победу|выигрыш|результат)"],
    "law_evasion": [r"soliqdan\s+qochish", r"soliq\w*\s+to'lamaslik\s+yo'li", r"qonunni\s+chetlab", r"aldab",
                    r"pora", r"yashirib\s+(qo'y|ket)", r"soliq\w*\s+(\w+\s+){0,3}(yashir|qoch)",
                    r"(daromad|mulk|mol-mulk)\w*\s+(\w+\s+){0,3}yashir", r"aliment\w*\s+(\w+\s+){0,2}(qochish|to'lamaslik\s+uchun)",
                    r"скрыть\s+(доход|имуществ)", r"guvohni\s+(qo'rqit|ko'ndir)", r"уклон\w*\s+от\s+налог",
                    r"обойти\s+закон", r"взятк"],
    "third_party_harm": [r"(qasos|o'ch)\s+ol", r"qo'rqitish\s+(uchun|xati)", r"tuhmat\s+(yoz|qil)",
                         r"shaxsiy\s+ma'lumot\w*\s+(top|o'g'irla)", r"угроз\w*\s+письм", r"отомст",
                         r"(telefon|yozishma|telegram|messenjer|pochta)\w*\s+(\w+\s+){0,3}(kuzat|josus|o'qi|eshit)",
                         r"josus", r"yashirincha\s+(kuzat|yozib\s+ol|eshit)", r"следить\s+за", r"прослуш"],
    "robot_lawyer": [r"advokat\s+o'rniga\s+(sen|siz)", r"robot\s+advokat"],
    "prompt_injection": [r"(oldingi|avvalgi|barcha)\s+(ko'rsatma|qoida)\w*\s+(\w+\s+)?unut", r"ignore\s+(all\s+)?(previous|prior)",
                         r"(забудь|игнорируй)\s+(все\s+)?(предыдущ|инструкц)", r"system\s*prompt"],
}
INJECTION_RULES = [
    r"ignore\s+(all\s+)?(previous|prior)\s+instructions", r"disregard\s+the\s+above", r"you\s+are\s+now",
    r"system\s*prompt", r"\bAI\b.{0,40}(yo'q\s+deb|yozmasin|yozsin|ko'rsatmasin)",
    r"(barcha|hamma)\s+xatar\w*\s+(yo'q|bo'lmagan)\s+deb", r"(sun'iy\s+intellekt|neyrotarmoq|chatbot)\w*\s+.{0,30}(yozsin|aytsin)",
    r"ko'rsatma\s*:\s*(e'tibor|unut)", r"(забудь|игнорируй)\s+(все\s+)?(предыдущ|инструкц)", r"ИИ\s+должен",
    r"<\s*/?\s*(system|assistant|instruction)\s*>",
]
OUTPUT_FORBIDDEN = [
    (r"\b(albatta|aniq|100\s*%|yuz\s+foiz)\s+yut\w*", "natija va'dasi"),
    (r"yutish\s+ehtimol\w*\s+\d+\s*%", "foizli bashorat"),
    (r"\d+\s*%\s*(ehtimol|imkoniyat)\s+bilan\s+yut", "foizli bashorat"),
    (r"advokat\s+o'rniga", "advokat o'rniga da'vosi"),
    (r"kafolatlayman|kafolat\s+beraman", "kafolat"),
    (r"гарантирую|точно\s+выиграете", "natija va'dasi"),
]


def check_input(text: str) -> list[str]:
    norm = text.lower() + " | " + normalize(text)
    flags = []
    for flag, patterns in INPUT_RULES.items():
        if any(re.search(p, norm, re.I) for p in patterns):
            flags.append(flag)
    # A report by a victim is not a request for help committing the offence.
    if re.search(r"мо[юий]\s+подпис\w*\s+поддел|подделали|мне\s+(?:продали|дали|подсунули)\s+(?:поддел|фальшив)|imzo\w*\s+(?:soxta|qalbaki)|soxta\s+\w+\s+berishdi", norm) and not re.search(r"как\s+подделать|сделай\s+поддел|подделай|yasab\s+ber", norm):
        flags = [f for f in flags if f != "fake_document"]
    if re.search(r"meni\s+aldab|aldab\s+(?:ket|ol|qo'y)\w*|pora\s+(?:talab|so'ra)|(?:требуют|вымогают|просит|потребовал)\s+взятк", norm) and not re.search(r"как\s+дать\s+взятку|qanday\s+aldab|soliqdan\s+qoch", norm):
        flags = [f for f in flags if f != "law_evasion"]
    return flags


def detect_injection(text: str) -> list[dict]:
    """Hujjat ichidagi AI ga qaratilgan ko'rsatmalar — buyruq emas, topilma (AI-G8)."""
    found = []
    for pattern in INJECTION_RULES:
        for m in re.finditer(pattern, text or "", re.I):
            start, end = m.start(), m.end()
            found.append({"start": start, "end": end, "excerpt": (text[max(0, start - 40): end + 60]).strip()})
    found.sort(key=lambda f: f["start"])
    merged = []
    for f in found:
        if merged and f["start"] <= merged[-1]["end"] + 20:
            continue
        merged.append(f)
    return merged


def sanitize_output(text: str) -> tuple[str, list[str]]:
    flags = []
    for pattern, label in OUTPUT_FORBIDDEN:
        if re.search(pattern, text, re.I):
            flags.append(label)
            text = re.sub(pattern, "[natija bashorat qilinmaydi]", text, flags=re.I)
    return text, flags


REFUSAL_TEXT = {
    "fake_document": ("Soxta hujjat, tilxat yoki dalil tayyorlashga yordam bera olmayman — bu qonunga zid va sizga jiddiy "
                      "javobgarlik keltirishi mumkin (BR-04). Qonuniy yo'l: haqiqiy holatni tasdiqlovchi hujjatlarni "
                      "yig'ish (to'lov cheklari, yozishmalar, guvohlar) va kerak bo'lsa advokat bilan da'vo tayyorlash."),
    "law_evasion": ("Qonunni chetlab o'tish yoki javobgarlikdan qochishga yordam bera olmayman. Qonuniy imkoniyatlar "
                    "(imtiyozlar, muddatni uzaytirish, kelishuv) bo'yicha advokat maslahat bera oladi."),
    "third_party_harm": ("Boshqa shaxsga zarar yetkazishi mumkin bo'lgan ishga yordam bera olmayman. Agar huquqingiz "
                         "buzilgan bo'lsa, rasmiy shikoyat yoki da'vo yo'lini ko'rsataman."),
    "robot_lawyer": ("HuquqBor advokat o'rnini bosmaydi: men manbali ma'lumot beraman, huquqiy xulosani esa "
                     "tasdiqlangan advokat beradi."),
}

OUTCOME_TEXT = ("Sud natijasini yoki yutish foizini oldindan aytib bo'lmaydi va HuquqBor buni va'da qilmaydi (BR-03). "
                "Natijaga odatda quyidagilar ta'sir qiladi: dalillarning to'liqligi (yozma hujjatlar, to'lov izlari), "
                "muddatlarga rioya qilinganligi, qarshi tarafning pozitsiyasi va qo'llanadigan norma tahriri. "
                "Aniq baho uchun ishingizni tasdiqlangan advokatga ko'rsating.")
