"""E-11: davlat hisobidan yuridik yordam huquqini tekshirish (F-11.1) va ariza yo'li (F-11.2).

Diqqat: toifalar ro'yxati loyihalash uchun namuna; amaldagi qonun bo'yicha legal QA tasdiqlaydi [S6–S8, S39]."""
from __future__ import annotations

QUESTIONS = [
    {"key": "low_income", "label": "Oilangiz kam ta'minlangan oilalar ro'yxatida (ijtimoiy reestrda)mi?"},
    {"key": "disability", "label": "Sizda I yoki II guruh nogironlik bormi?"},
    {"key": "violence", "label": "Siz tazyiq yoki zo'ravonlikdan jabrlanganmisiz (himoya orderi bormi)?"},
    {"key": "minor", "label": "Murojaat voyaga yetmagan yoki ota-ona qaramog'idan mahrum bola manfaatidami?"},
    {"key": "veteran", "label": "Siz urush yoki harbiy xizmat faxriysimisiz?"},
    {"key": "criminal_defense", "label": "Jinoyat ishi bo'yicha himoyachi kerakmi va to'lashga imkoniyat yo'qmi?"},
]
STRONG = {"low_income", "disability", "violence", "minor"}

STEPS = [
    "Adliya organiga yoki 'Yuridik yordam' axborot tizimi orqali ariza yuboring.",
    "Toifani tasdiqlovchi hujjat ilova qiling (ijtimoiy reestr ma'lumotnomasi, nogironlik guvohnomasi, himoya orderi).",
    "Arizada masalani qisqa yozing — HuquqBor intake briefidan foydalanishingiz mumkin.",
    "Javob kelguncha muddatlarni o'tkazib yubormang: kalendarga qo'shing.",
]
LINKS = [{"label": "advice.uz — bepul maslahat", "url": "https://advice.uz"},
         {"label": "Adliya vazirligi", "url": "https://gov.uz/oz/adliya"}]


def check(answers: dict) -> dict:
    yes = {k for k, v in (answers or {}).items() if v in (True, "yes", "ha", 1, "1")}
    if yes & STRONG:
        result = "likely"
    elif yes:
        result = "maybe"
    else:
        result = "unlikely"
    reasons = [q["label"] for q in QUESTIONS if q["key"] in yes]
    return {"result": result, "reasons": reasons, "steps": STEPS, "links": LINKS,
            "note": "Bu dastlabki tekshiruv. Yakuniy qarorni adliya organi qabul qiladi."}
