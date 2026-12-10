"""AI-01 huquqiy navigator (saralash): soha, shoshilinchlik U0–U3, muddat xavfi, advokat kerakligi, davlat yordami.
Darajani deterministik qoidalar belgilaydi (BR-13, RM-2): shubha bo'lsa yuqori daraja; LLM darajani o'zgartira olmaydi."""
from __future__ import annotations

import re
from datetime import date

from app.services.text import cyr_to_lat, detect_lang, detect_script, normalize

from app.models.legal import AREA_LABELS

ASSAULT = re.compile(r"\b(?:избил\w*|избит\w*|побил[аи]?|побои|напали|ударил[аи]?|бь[её]т|бьют|избивают|изнасил\w*|насили\w*|издеваются|kaltakla\w*|urishdi|urdi|urib\s+(?:ket|tashla)\w*|zo'ravonlik\w*|do'pposla\w*|zo'rlash\w*)\b", re.I)
FRAUD = re.compile(r"обман\w*|мошенни\w*|кинули|развели\s+на|аферист\w*|aldashdi|aldab|aldandi\w*|firibgar\w*", re.I)
PROPERTY = re.compile(r"\b(?:дом(?:а|ом|у|е)?|квартир\w*|жиль\w*|участ\w*|недвижим\w*|уй\w*|uy(?:im|ni|ga|dan|da|imni|imdan|imiz|imizni)?|hovli\w*|kvartira\w*|xonadon\w*|yer|kadastr\w*)\b", re.I)
AREA_LEXICON = {
    "civil": ["наслед", "завещан", "дарени", "расписк", "долг", "кредит", "ипотек", "имуществен", "возмещен", "нотари", "авария", "дтп", "страхов", "meros", "vasiyat", "qarz", "kredit", "hadya", "sug'urta", "zarar", "tilxat"],
    "labor": ["ishdan", "bo'shat", "ish haq", "oylik", "maosh", "ish beruvchi", "ishberuvchi", "mehnat", "ta'til",
              "kasallik varaqa", "ishxona", "xodim", "direktor", "ishga tikla", "ishga qabul", "smena", "ishdan chiqar", "sinov muddat", "ishga kir",
              "mehnat shartnom", "ish joy", "ishlayman", "испытательн", "работ",
              "увол", "зарплат", "работодател", "трудов", "отпуск", "больничн"],
    "family": ["ajrash", "ajral", "nikoh", "aliment", "nafaqa", "turmush o'rtog", "erim", "xotinim", "farzand",
               "vasiy", "otalik", "развод", "алимент", "брак расторг", "супруг", "опек"],
    "housing": ["недвижим", "кадастр", "земельн", "застройщик", "uy sot", "kadastr", "ijara", "ijarach", "kvartira", "uy-joy", "uy egasi", "kommunal", "depozit", "garov puli",
                "ko'chirib", "chiqarib yubor", "uydan haydash", "uydan chiqar", "ko'chaga", "chiqib ket", "uy egas",
                "propiska", "xonadon", "аренд", "квартир", "жиль",
                "хозяин квартиры", "выселя", "коммунал"],
    "consumer": ["tovar", "xarid", "sotib old", "do'kon", "qaytar", "almashtir", "nuqson", "sifatsiz", "brak",
                 "onlayn do'kon", "yetkazib berish", "kafolat muddat", "chek", "telefon sotib", "xizmat sifat",
                 "магазин", "товар", "возврат", "некачествен", "гарантийн", "покупк"],
    "business": ["mchj", "yatt", "kontragent", "yetkazib beruvchi", "pudrat", "hisob-faktura", "debitor", "talabnoma",
                 "biznes", "tadbirkor", "postavka", "xaridor kompaniya", "shartnoma bo'yicha to'lov", "kompaniyamiz",
                 "hamkor", "neustoyka", "penya", "bir tomonlama", "shartnoma shart", "shartnomada", "неустойк", "договор",
                 "контрагент", "поставк", "предпринимател", "подряд", "претензи"],
    "criminal": ["мошенни", "обманул", "избил", "побои", "насили", "угрож", "вымог", "украл", "краж", "шантаж", "firibgar", "aldashdi", "kaltak", "o‘g‘ir", "ushlab tur", "ushlab ol", "ushlandi", "ushlangan", "hibs", "militsiya", "politsiya", "iib", "tergov", "so'roq", "jinoyat", "qamoq",
                 "terg'ov", "задерж", "полици", "следовател", "допрос", "уголовн", "арест", "zaderj", "politsi"],
    "procedure": ["sud majlis", "da'vo ariza", "apellyatsiya", "chaqiruv qog'oz", "sud qaror", "ijro varaq",
                  "суд", "иск", "апелляц", "повестк"],
    "legal_aid": ["bepul advokat", "davlat hisobidan", "pulim yo'q", "advokatga pulim", "бесплатн адвокат", "kam ta'minlangan",
                  "bepul yuridik", "davlat yuridik yordam"],
    "advocacy": ["advokat bilan shartnoma", "advokatlik siri", "advokat haq", "advokat ustidan", "advokatlik tuzilma",
                 "advokatlik byuro", "договор с адвокат"],
}

U3_PATTERNS = [
    r"ushlab\s*tur", r"ushlab\s*ol(ish|di)", r"\bushlan(di|gan|ib)\b", r"ushlashdi", r"hibsga\s*ol",
    r"qamab\s*qo'y", r"(militsiya|politsiya|iib)\w*\s+(olib\s*ket|chaqir)",
    r"zo'ravonlik", r"\burdi\b", r"uryapti", r"kaltakla", r"o'ldira", r"tahdid", r"bola\w*\s+xavf",
    r"bolani\s+olib\s+ket", r"zo'rlab", r"kuch\s+ishlatib", r"ko'chaga\s+(ot|chiqarib|haydab)", r"sud\s+bugun", r"bugun\s+sud", r"majlis\s+bugun", r"bugun\s+majlis",
    r"задерж", r"избил", r"бьет", r"угрожа", r"суд\s+сегодня", r"сегодня\s+суд",
]
U2_PATTERNS = [
    r"ertaga\s+sud", r"sud\s+ertaga", r"ertaga\s+majlis", r"chaqiruv\s+qog'oz", r"повестк", r"\b(1|2|3|bir|ikki|uch)\s+kun\w*\s+(qoldi|ichida)",
    r"muddat\w*\s+(tugayapti|tugaydi|ertaga)", r"ertaga\s+(oxirgi|muddat)", r"завтра\s+суд", r"срок\s+истекает",
]
DEADLINE_SIGNALS = {
    "labor": [r"bo'shat", r"ishdan\s+(chiqar|haydal|ol)", r"увол", r"ish\s*haq\w*\s+(berilmay|to'lanmay|bermay)",
              r"oylik\w*\s+(berma|bermay|to'lanma)"],
    "consumer": [r"qaytar", r"almashtir", r"возврат", r"nuqson", r"brak"],
    "housing": [r"chiqarib\s+yubor", r"chiqib\s+ket", r"ko'chirib", r"haydash", r"выселя", r"depozit\w*\s+qaytarma"],
    "procedure": [r"sud\s+qaror", r"hal\s+qiluv", r"apellyatsiya", r"решени\w+\s+суд"],
    "family": [r"aliment\w*\s+to'lanma", r"aliment\w*\s+bermay"],
    "business": [r"talabnoma", r"претензи", r"to'lov\w*\s+kechik", r"qarzdor"],
}
AID_SIGNALS = [r"kam\s+ta'minlangan", r"nogiron", r"zo'ravonlik", r"yetim", r"pensioner", r"nafaqaxo'r",
               r"pulim\s+yo'q", r"to'lashga\s+pul", r"ijtimoiy\s+reestr", r"малоимущ", r"инвалид", r"нет\s+денег"]

QUESTIONS = {
    "labor": ["Ishdan bo'shatish to'g'risidagi buyruq bormi?", "Buyruqni qachon oldingiz (sana)?",
              "Mehnat shartnomasi turi: muddatli yoki muddatsiz?", "Necha oylik ish haqi to'lanmagan?"],
    "family": ["Nikoh FHDYo organida qayd etilganmi?", "Voyaga yetmagan farzandlar bormi, nechta?",
               "Ikkala tomon ajrashishga rozimi?", "Umumiy mol-mulk (uy, avtomobil) bormi?"],
    "housing": ["Ijara shartnomasi yozma tuzilganmi?", "Shartnoma muddati qachon tugaydi?",
                "Uy egasi sizni qachon va qanday ogohlantirdi?", "Depozit (garov puli) qancha va qaytarilmaganmi?"],
    "consumer": ["Tovarni qachon sotib oldingiz (sana)?", "Chek yoki to'lov tasdig'i bormi?",
                 "Nuqson qachon aniqlandi va sotuvchiga murojaat qildingizmi?", "Tovar onlayn yoki do'kondan olinganmi?"],
    "business": ["Shartnoma yozma tuzilganmi va to'lov muddati qanday belgilangan?", "Qarz summasi va kechikish necha kun?",
                 "Talabnoma (pretenziya) yuborilganmi?", "Shartnomada nizolar qaysi sudda ko'rilishi yozilganmi?"],
    "procedure": ["Sud ishi raqami bormi?", "Sud qarori qachon e'lon qilingan yoki qo'lingizga olgansiz?",
                  "Siz da'vogarmisiz yoki javobgar?", "Advokatingiz bormi?"],
    "criminal": ["Qayerda va qachon ushlab turildingiz?", "Advokat bilan bog'lana oldingizmi?"],
    "general": ["Voqea qachon sodir bo'ldi (sana)?", "Qaysi tashkilot yoki shaxs bilan nizo?",
                "Qo'lingizda qanday hujjatlar bor?", "Nima natijaga erishmoqchisiz?"],
}
QUESTIONS_RU = {
    "labor": ["Есть ли приказ об увольнении?", "Когда вы получили приказ (дата)?",
              "Тип трудового договора: срочный или бессрочный?", "За сколько месяцев не выплачена зарплата?"],
    "general": ["Когда произошло событие (дата)?", "С кем спор (организация или лицо)?",
                "Какие документы у вас есть?", "Какого результата вы хотите?"],
}
MONTHS = {"yanvar": 1, "fevral": 2, "mart": 3, "aprel": 4, "may": 5, "iyun": 6, "iyul": 7, "avgust": 8,
          "sentabr": 9, "oktabr": 10, "noyabr": 11, "dekabr": 12}


def _hits(norm: str, words: list[str]) -> list[str]:
    return [w for w in words if w in norm]


def extract_event_date(text: str, today: date | None = None) -> date | None:
    today = today or date.today()
    norm = normalize(text)
    m = re.search(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", norm)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            pass
    m = re.search(r"\b(\d{4})-(\d{2})-(\d{2})\b", norm)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            pass
    m = re.search(r"\b(\d{4})\s*-?\s*yil\w*\s+(\d{1,2})\s*-?\s*(" + "|".join(MONTHS) + r")", norm)
    if m:
        try:
            return date(int(m.group(1)), MONTHS[m.group(3)], int(m.group(2)))
        except ValueError:
            pass
    m = re.search(r"\b(\d{1,2})-?\s*(" + "|".join(MONTHS) + r")\w*(?:\s+(\d{4}))?", norm)
    if m:
        year = int(m.group(3)) if m.group(3) else today.year
        try:
            d = date(year, MONTHS[m.group(2)], int(m.group(1)))
            return d if d <= today or m.group(3) else date(year - 1, d.month, d.day)
        except ValueError:
            pass
    m = re.search(r"\b(20\d{2})\s*-?\s*yil", norm)
    if m:
        return date(int(m.group(1)), 6, 30)
    return None


AREA_RU = {"labor": "Трудовое право", "family": "Семейное право", "housing": "Жильё и аренда",
           "consumer": "Права потребителей", "business": "Договоры малого бизнеса", "civil": "Гражданское право",
           "procedure": "Судебный процесс", "criminal": "Уголовное право", "legal_aid": "Юридическая помощь",
           "advocacy": "Адвокатура", "general": "Общие вопросы"}


def triage(text: str, *, today: date | None = None, locale=None) -> dict:
    norm = text.lower() + " | " + normalize(text)
    if detect_script(norm) == "cyrl":
        # ruscha matn: kirill shakli va lotin transliteratsiyasi bo'yicha ham tekshiriladi
        norm = f"{norm} | {cyr_to_lat(norm)}"
    scores = {area: _hits(norm, words) for area, words in AREA_LEXICON.items()}
    ranked = sorted(scores.items(), key=lambda kv: len(kv[1]), reverse=True)
    area = ranked[0][0] if ranked and ranked[0][1] else "general"
    if area == "procedure":
        # sud — protsess; mazmun sohasi bo'lsa, o'shani tanlaymiz
        second = next((a for a, h in ranked[1:] if h and a not in ("procedure", "legal_aid")), None)
        area = second or "procedure"
    if area == "legal_aid":
        second = next((a for a, h in ranked[1:] if h and a != "legal_aid"), None)
        area = second or "legal_aid"

    incident = ""
    if ASSAULT.search(norm):
        incident, area = "assault", "criminal"
    elif FRAUD.search(norm):
        incident = "property_fraud" if PROPERTY.search(norm) else "fraud"
        area = "housing" if incident == "property_fraud" else "criminal"
    urgency, signals = "U0", []
    u3 = [p for p in U3_PATTERNS if re.search(p, norm)]
    u2 = [p for p in U2_PATTERNS if re.search(p, norm)]
    deadline_hits = [p for p in DEADLINE_SIGNALS.get(area, []) if re.search(p, norm)]
    if u3 or incident == "assault":
        urgency, signals = "U3", u3
    elif u2:
        urgency, signals = "U2", u2
    elif deadline_hits or re.search(r"nizo|da'vo|shikoyat|спор", norm):
        urgency, signals = "U1", deadline_hits or ["nizo"]
    if not incident and area == "criminal" and urgency in ("U0", "U1") and re.search(r"hozir|ayni\s+paytda|сейчас", norm):
        urgency = "U3"   # RM-2: konservativ

    lang = locale.split("-")[0] if locale else detect_lang(text)
    if not locale and re.search(r"избил|обманул|побои|мошенни|напали|побили", text, re.I):
        lang = "ru"
    questions = (QUESTIONS_RU.get(area) or QUESTIONS_RU["general"]) if lang == "ru" else QUESTIONS.get(area, QUESTIONS["general"])
    if incident:
        questions = {
            "assault": ["Вы сейчас в безопасности?", "Когда это произошло и нужна ли вам срочная помощь?"] if lang == "ru" else
                       ["Hozir xavfsiz joydamisiz?", "Voqea qachon yuz berdi, shoshilinch yordam kerakmi?"],
            "property_fraud": ["Речь о покупке, продаже, аренде или переоформлении жилья?", "Вы уже передали деньги или подписали документы?"] if lang == "ru" else
                        ["Uy oldi-sotdisi, ijara yoki qayta rasmiylashtirish haqida gapiryapsizmi?", "Pul berdingizmi yoki hujjat imzoladingizmi?"],
            "fraud": ["Что вам обещали и что произошло?", "Вы передали деньги или доступ к счёту?"] if lang == "ru" else
                     ["Sizga nima va’da qilishdi va nima sodir bo‘ldi?", "Pul yoki hisobga kirish ma’lumotini berdingizmi?"],
        }[incident]
    state_aid = any(re.search(p, norm) for p in AID_SIGNALS) or bool(scores.get("legal_aid"))
    lawyer_needed = bool(incident) or urgency in ("U2", "U3") or area in ("criminal", "procedure") or bool(re.search(r"sud|суд", norm))
    return {
        "area": area, "incident": incident,
        "area_label": (AREA_RU if lang == "ru" else AREA_LABELS).get(area, area),
        "urgency": urgency,
        "emergency": urgency == "U3",
        "deadline_risk": bool(deadline_hits) or urgency in ("U1", "U2"),
        "lawyer_needed": lawyer_needed,
        "state_aid_possible": state_aid,
        "questions": questions[:4],
        "signals": {"area": scores.get(area, [])[:5], "urgency": [s.replace("\\s+", " ").replace("\\", "") for s in signals][:3]},
        "event_date": extract_event_date(text, today),
        "lang": lang,
        "script": ("latn" if locale == "uz-latn" else "cyrl") if locale else detect_script(text),
    }
