"""Hujjat konstruktori uchun DEMO shablonlar (F-5). Matnlar namunaviy: legal QA (advokat) tasdiqlamaguncha
production'da 'approved' qilinmasligi kerak. Seed demo rejimida ularni 'approved' qiladi va bu holat admin
panelida 'demo' deb ko'rinadi."""

FOOTER = ("\n\n— — —\nUshbu hujjat HuquqBor konstruktorida namunaviy shablon asosida tayyorlangan. "
          "Topshirishdan oldin ma'lumotlarni tekshiring; murakkab holatda advokat bilan maslahatlashing.")

F = dict  # qisqa yozuv


def _person(prefix="applicant", label="Ariza beruvchi"):
    return [
        F(name=f"{prefix}_name", label=f"{label}: F.I.Sh.", type="text", required=True, placeholder="Karimova Nodira Akmalovna"),
        F(name=f"{prefix}_address", label=f"{label}: manzil", type="text", required=True, placeholder="Toshkent sh., Chilonzor t., ..."),
        F(name=f"{prefix}_phone", label=f"{label}: telefon", type="phone", required=True, placeholder="+998 90 123 45 67"),
    ]


TEMPLATES = [
    {
        "code": "labor-reinstatement", "area": "labor", "kind": "ariza", "title": "Ishga tiklash to'g'risida da'vo arizasi",
        "description": "Noqonuniy ishdan bo'shatilganda sudga beriladigan da'vo arizasi.",
        "filing_place": "Fuqarolik ishlari bo'yicha tuman (shahar) sudi; my.sud.uz orqali elektron",
        "state_duty_url": "https://my.sud.uz", "attachments": ["Bo'shatish buyrug'i nusxasi", "Mehnat shartnomasi nusxasi", "Pasport nusxasi"],
        "law_refs": [("labor", "1"), ("labor", "3"), ("labor", "5")],
        "fields": _person() + [
            F(name="employer_name", label="Ish beruvchi nomi", type="text", required=True, placeholder="\"Ofis Servis\" MChJ"),
            F(name="employer_address", label="Ish beruvchi manzili", type="text", required=True),
            F(name="position", label="Lavozim", type="text", required=True),
            F(name="hired_at", label="Ishga qabul qilingan sana", type="date", required=True),
            F(name="dismissed_at", label="Bo'shatish buyrug'i sanasi", type="date", required=True),
            F(name="order_received_at", label="Buyruq nusxasi olingan sana", type="date", required=True,
              help="Sudga murojaat muddati shu kundan hisoblanadi"),
            F(name="reason", label="Bo'shatish asosi (buyruqdagi)", type="text", required=True),
            F(name="circumstances", label="Nima uchun noqonuniy deb hisoblaysiz", type="textarea", required=True),
            F(name="court_name", label="Sud nomi", type="text", required=True, placeholder="Chilonzor tumanlararo fuqarolik ishlari sudi"),
        ],
        "rules": [{"type": "date_order", "a": "hired_at", "b": "dismissed_at", "message": "Bo'shatish sanasi ishga qabul sanasidan oldin bo'lishi mumkin emas"},
                  {"type": "date_order", "a": "dismissed_at", "b": "order_received_at", "message": "Buyruq nusxasi buyruqdan oldin olinishi mumkin emas"},
                  {"type": "not_future", "field": "dismissed_at"}],
        "body": """{{court_name}}ga

Da'vogar: {{applicant_name}}
Manzil: {{applicant_address}}, tel.: {{applicant_phone}}

Javobgar: {{employer_name}}
Manzil: {{employer_address}}

DA'VO ARIZASI
(ishga tiklash to'g'risida)

Men {{hired_at}} dan boshlab {{employer_name}}da {{position}} lavozimida ishlaganman. {{dismissed_at}} dagi buyruq bilan "{{reason}}" asosida ishdan bo'shatildim. Buyruq nusxasini {{order_received_at}} da oldim.

Bo'shatishni quyidagi sabablarga ko'ra noqonuniy deb hisoblayman:
{{circumstances}}

Yuqoridagilarga asoslanib, SO'RAYMAN:
1. {{dismissed_at}} dagi ishdan bo'shatish to'g'risidagi buyruqni bekor qilish.
2. Meni avvalgi lavozimimga tiklash.
3. Majburiy progul vaqti uchun o'rtacha ish haqini undirish.

Ilovalar: bo'shatish buyrug'i nusxasi, mehnat shartnomasi nusxasi, pasport nusxasi.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "labor-wage-claim", "area": "labor", "kind": "ariza", "title": "Ish haqini undirish to'g'risida ariza",
        "description": "To'lanmagan ish haqi yoki hisob-kitobni undirish uchun.", "filing_place": "Tuman (shahar) sudi yoki mehnat inspeksiyasi",
        "attachments": ["Mehnat shartnomasi", "Ish haqi qarzini ko'rsatuvchi hujjatlar"],
        "law_refs": [("labor", "2"), ("labor", "4"), ("labor", "5")],
        "fields": _person() + [
            F(name="employer_name", label="Ish beruvchi nomi", type="text", required=True),
            F(name="period", label="Qaysi davr uchun to'lanmagan", type="text", required=True, placeholder="2026-yil sentyabr–oktyabr"),
            F(name="amount", label="Qarz summasi (so'm)", type="number", required=True),
            F(name="court_name", label="Sud yoki inspeksiya nomi", type="text", required=True),
        ],
        "rules": [],
        "body": """{{court_name}}ga

Ariza beruvchi: {{applicant_name}}, {{applicant_address}}, tel.: {{applicant_phone}}
Javobgar: {{employer_name}}

ARIZA
(ish haqini undirish to'g'risida)

{{employer_name}} menga {{period}} davr uchun {{amount}} so'm ish haqini to'lamagan. Ish beruvchiga og'zaki va yozma murojaat qildim, ammo qarz to'lanmadi.

SO'RAYMAN: javobgardan mening foydamga {{amount}} so'm ish haqi qarzini va kechiktirish uchun kompensatsiyani undirish.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "labor-inspection", "area": "labor", "kind": "shikoyat", "title": "Mehnat inspeksiyasiga shikoyat",
        "description": "Mehnat huquqlari buzilganda davlat mehnat inspeksiyasiga murojaat.", "filing_place": "Davlat mehnat inspeksiyasining hududiy bo'limi",
        "law_refs": [("labor", "4")],
        "fields": _person() + [
            F(name="employer_name", label="Ish beruvchi", type="text", required=True),
            F(name="violation", label="Qanday huquqingiz buzildi", type="textarea", required=True),
        ],
        "rules": [],
        "body": """Davlat mehnat inspeksiyasiga

Murojaatchi: {{applicant_name}}, {{applicant_address}}, tel.: {{applicant_phone}}

SHIKOYAT

{{employer_name}} tomonidan mening mehnat huquqlarim buzilmoqda:
{{violation}}

Ish beruvchida tekshiruv o'tkazishingizni va buzilishlarni bartaraf etish choralarini ko'rishingizni so'rayman.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "consumer-return", "area": "consumer", "kind": "talabnoma", "title": "Sifatsiz tovar uchun pulni qaytarish talabnomasi",
        "description": "Sotuvchiga beriladigan yozma talab (pulni qaytarish yoki almashtirish).", "filing_place": "Sotuvchiga (ikki nusxada, biri imzolab qaytariladi)",
        "attachments": ["Chek yoki to'lov tasdig'i", "Kafolat taloni (bo'lsa)"],
        "law_refs": [("consumer", "1"), ("consumer", "3")],
        "fields": _person("buyer", "Xaridor") + [
            F(name="seller_name", label="Sotuvchi (do'kon) nomi", type="text", required=True),
            F(name="product", label="Tovar nomi", type="text", required=True),
            F(name="purchase_date", label="Xarid sanasi", type="date", required=True),
            F(name="price", label="Narxi (so'm)", type="number", required=True),
            F(name="defect", label="Aniqlangan nuqson", type="textarea", required=True),
            F(name="demand", label="Talab", type="select", required=True, options=[
                {"value": "refund", "label": "pulni qaytarish"}, {"value": "replace", "label": "tovarni almashtirish"},
                {"value": "repair", "label": "bepul ta'mirlash"}]),
        ],
        "rules": [{"type": "not_future", "field": "purchase_date"}],
        "body": """{{seller_name}} rahbariga

Xaridor: {{buyer_name}}, {{buyer_address}}, tel.: {{buyer_phone}}

TALABNOMA

{{purchase_date}} da sizning do'koningizdan {{product}} ni {{price}} so'mga sotib oldim. Foydalanish jarayonida quyidagi nuqson aniqlandi:
{{defect}}

Iste'molchilar huquqlarini himoya qilish to'g'risidagi qonunga asosan, {{demand}}ni talab qilaman. Talab qonunda belgilangan muddatda qondirilmasa, sudga murojaat qilishga majbur bo'laman.

Ilova: chek nusxasi.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "housing-lease", "area": "housing", "kind": "shartnoma", "title": "Turar joy ijarasi shartnomasi",
        "description": "Kvartira yoki uyni ijaraga berish/olish uchun yozma shartnoma.", "is_premium": False,
        "law_refs": [("housing", "1"), ("housing", "2"), ("housing", "3"), ("housing", "4")],
        "fields": _person("landlord", "Ijaraga beruvchi") + _person("tenant", "Ijarachi") + [
            F(name="property_address", label="Uy-joy manzili", type="text", required=True),
            F(name="rent", label="Oylik ijara haqi (so'm)", type="number", required=True),
            F(name="deposit", label="Garov puli (so'm)", type="number", required=False),
            F(name="start_date", label="Boshlanish sanasi", type="date", required=True),
            F(name="end_date", label="Tugash sanasi", type="date", required=True),
            F(name="pay_day", label="Har oyning nechanchi kunida to'lanadi", type="number", required=True),
            F(name="utilities", label="Kommunal to'lovlarni kim to'laydi", type="select", required=True, options=[
                {"value": "tenant", "label": "Ijarachi"}, {"value": "landlord", "label": "Ijaraga beruvchi"}]),
        ],
        "rules": [{"type": "date_order", "a": "start_date", "b": "end_date", "message": "Tugash sanasi boshlanish sanasidan keyin bo'lishi kerak"}],
        "body": """TURAR JOY IJARASI SHARTNOMASI

Ijaraga beruvchi: {{landlord_name}}, {{landlord_address}}, tel.: {{landlord_phone}}
Ijarachi: {{tenant_name}}, {{tenant_address}}, tel.: {{tenant_phone}}

1. Shartnoma predmeti. Ijaraga beruvchi {{property_address}} manzilidagi uy-joyni ijarachiga yashash uchun vaqtincha foydalanishga beradi.
2. Muddat. {{start_date}} dan {{end_date}} gacha.
3. Ijara haqi. Oyiga {{rent}} so'm, har oyning {{pay_day}}-kunigacha to'lanadi.
4. Garov puli. {{deposit}} so'm; shartnoma tugagach, uy-joy qabul qilingan holatda qaytarilsa, to'liq qaytariladi. Ushlab qolish faqat isbotlangan zarar miqdorida.
5. Kommunal to'lovlar: {{utilities}}.
6. Muddatidan oldin bekor qilish. Tomonlar bir-birini kamida bir oy oldin yozma ogohlantiradi.
7. Nizolar muzokara yo'li bilan, kelishilmasa sud tartibida hal qilinadi.

Ijaraga beruvchi: ____________        Ijarachi: ____________"""
    },
    {
        "code": "housing-deposit-claim", "area": "housing", "kind": "talabnoma", "title": "Garov pulini qaytarish talabnomasi",
        "description": "Ijara tugagach garov puli qaytarilmasa.", "law_refs": [("housing", "3")],
        "fields": _person("tenant", "Ijarachi") + [
            F(name="landlord_name", label="Ijaraga beruvchi", type="text", required=True),
            F(name="property_address", label="Uy-joy manzili", type="text", required=True),
            F(name="deposit", label="Garov puli (so'm)", type="number", required=True),
            F(name="moved_out", label="Uy-joy topshirilgan sana", type="date", required=True),
        ],
        "rules": [{"type": "not_future", "field": "moved_out"}],
        "body": """{{landlord_name}}ga

Ijarachi: {{tenant_name}}, {{tenant_address}}, tel.: {{tenant_phone}}

TALABNOMA
(garov pulini qaytarish to'g'risida)

{{property_address}} manzilidagi uy-joyni {{moved_out}} da qabul qilingan holatda topshirdim. Shartnoma bo'yicha to'langan {{deposit}} so'm garov puli hozirgacha qaytarilmadi.

10 kun ichida garov pulini qaytarishingizni talab qilaman. Aks holda sudga murojaat qilaman.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "family-alimony", "area": "family", "kind": "ariza", "title": "Aliment undirish to'g'risida da'vo arizasi",
        "description": "Voyaga yetmagan farzand uchun aliment.", "filing_place": "Fuqarolik ishlari bo'yicha tuman (shahar) sudi",
        "attachments": ["Bolaning tug'ilganlik guvohnomasi nusxasi", "Nikoh (ajrim) guvohnomasi nusxasi"],
        "law_refs": [("family", "2")],
        "fields": _person() + _person("defendant", "Javobgar")[:2] + [
            F(name="children", label="Farzand(lar) F.I.Sh. va tug'ilgan sanasi", type="textarea", required=True),
            F(name="court_name", label="Sud nomi", type="text", required=True),
        ],
        "rules": [],
        "body": """{{court_name}}ga

Da'vogar: {{applicant_name}}, {{applicant_address}}, tel.: {{applicant_phone}}
Javobgar: {{defendant_name}}, {{defendant_address}}

DA'VO ARIZASI
(aliment undirish to'g'risida)

Javobgar quyidagi voyaga yetmagan farzand(lar)ning otasi (onasi):
{{children}}
Javobgar farzand(lar)ni ixtiyoriy ta'minlamayapti.

SO'RAYMAN: javobgardan farzand(lar) voyaga yetgunga qadar uning daromadidan ulush sifatida aliment undirish.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "business-pretension", "area": "business", "kind": "talabnoma", "title": "Kontragentga talabnoma (pretenziya)",
        "description": "Shartnoma bo'yicha qarz yoki majburiyat bajarilmaganda sudgacha talab.",
        "law_refs": [("business", "1"), ("business", "3"), ("business", "4")],
        "fields": [
            F(name="company_name", label="Kompaniyangiz nomi", type="text", required=True),
            F(name="company_tin", label="STIR", type="text", required=True),
            F(name="counterparty", label="Kontragent nomi", type="text", required=True),
            F(name="contract_no", label="Shartnoma raqami", type="text", required=True),
            F(name="contract_date", label="Shartnoma sanasi", type="date", required=True),
            F(name="debt", label="Qarz summasi (so'm)", type="number", required=True),
            F(name="due_date", label="To'lov muddati", type="date", required=True),
            F(name="reply_days", label="Javob muddati (kun)", type="number", required=True),
        ],
        "rules": [{"type": "date_order", "a": "contract_date", "b": "due_date"}],
        "body": """{{counterparty}} rahbariga

{{company_name}} (STIR {{company_tin}})

TALABNOMA

{{contract_date}} dagi {{contract_no}}-sonli shartnomaga ko'ra, siz {{due_date}} gacha {{debt}} so'm to'lashingiz kerak edi. Majburiyat bajarilmadi.

Talabnomani olgan kundan boshlab {{reply_days}} kun ichida qarzni to'lashingizni talab qilamiz. Aks holda qarz, neustoyka va sud xarajatlarini undirish uchun sudga murojaat qilamiz.

Rahbar: ____________   M.O."""
    },
    {
        "code": "business-services", "area": "business", "kind": "shartnoma", "title": "Xizmat ko'rsatish shartnomasi", "is_premium": True,
        "description": "Kichik biznes uchun xizmat ko'rsatish shartnomasi namunasi.",
        "law_refs": [("business", "1"), ("business", "2")],
        "fields": [
            F(name="executor", label="Ijrochi", type="text", required=True),
            F(name="customer", label="Buyurtmachi", type="text", required=True),
            F(name="services", label="Xizmatlar tavsifi", type="textarea", required=True),
            F(name="price", label="Narxi (so'm)", type="number", required=True),
            F(name="start_date", label="Boshlanish", type="date", required=True),
            F(name="end_date", label="Tugash", type="date", required=True),
            F(name="penalty", label="Kechiktirish uchun penya (% kuniga)", type="number", required=True),
        ],
        "rules": [{"type": "date_order", "a": "start_date", "b": "end_date"}],
        "body": """XIZMAT KO'RSATISH SHARTNOMASI

Ijrochi: {{executor}}
Buyurtmachi: {{customer}}

1. Ijrochi quyidagi xizmatlarni ko'rsatadi: {{services}}
2. Muddat: {{start_date}} — {{end_date}}.
3. Narx: {{price}} so'm. To'lov dalolatnoma imzolangandan keyin 5 bank kuni ichida.
4. Har bir kechiktirilgan kun uchun {{penalty}}% penya, lekin kechiktirilgan summaning 50% idan oshmaydi.
5. Shartnoma shartlari faqat tomonlarning yozma kelishuvi bilan o'zgartiriladi.
6. Nizolar avval talabnoma tartibida (javob muddati 10 kun), so'ng sud tartibida hal qilinadi.

Ijrochi: ____________        Buyurtmachi: ____________"""
    },
    {
        "code": "civil-appeal", "area": "procedure", "kind": "shikoyat", "title": "Apellyatsiya shikoyati",
        "description": "Birinchi instansiya sudi qaroriga shikoyat.", "filing_place": "Qarorni chiqargan sud orqali yuqori sudga",
        "law_refs": [("procedure", "1"), ("procedure", "3")],
        "fields": _person() + [
            F(name="court_name", label="Qaror chiqargan sud", type="text", required=True),
            F(name="case_no", label="Ish raqami", type="text", required=True),
            F(name="decision_date", label="Qaror sanasi", type="date", required=True),
            F(name="grounds", label="Qaror nega noto'g'ri", type="textarea", required=True),
        ],
        "rules": [{"type": "not_future", "field": "decision_date"}],
        "body": """Viloyat (shahar) sudining fuqarolik ishlari bo'yicha sudlov hay'atiga
{{court_name}} orqali

Shikoyatchi: {{applicant_name}}, {{applicant_address}}, tel.: {{applicant_phone}}

APELLYATSIYA SHIKOYATI

{{court_name}}ning {{decision_date}} dagi {{case_no}}-sonli ish bo'yicha hal qiluv qarori bilan rozi emasman, chunki:
{{grounds}}

SO'RAYMAN: hal qiluv qarorini bekor qilish va yangi qaror qabul qilish.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "legal-aid-application", "area": "legal_aid", "kind": "ariza", "title": "Davlat hisobidan yuridik yordam olish arizasi",
        "description": "Kam ta'minlangan va boshqa toifalar uchun bepul yuridik yordam.", "filing_place": "Adliya organi (hududiy bo'lim)",
        "law_refs": [("legal_aid", "1"), ("legal_aid", "2")],
        "fields": _person() + [
            F(name="category", label="Toifa", type="select", required=True, options=[
                {"value": "low_income", "label": "kam ta'minlangan oila a'zosi"}, {"value": "disability", "label": "nogironligi bo'lgan shaxs"},
                {"value": "violence", "label": "tazyiq va zo'ravonlikdan jabrlangan"}, {"value": "other", "label": "boshqa toifa"}]),
            F(name="issue", label="Muammo qisqacha", type="textarea", required=True),
        ],
        "rules": [],
        "body": """Adliya bo'limiga

Ariza beruvchi: {{applicant_name}}, {{applicant_address}}, tel.: {{applicant_phone}}

ARIZA

Men {{category}} toifasiga kiraman. Quyidagi masala bo'yicha davlat hisobidan yuridik yordam ko'rsatishingizni so'rayman:
{{issue}}

Ilova: toifani tasdiqlovchi hujjat nusxasi.

Sana: ____________        Imzo: ____________"""
    },
    {
        "code": "power-of-attorney", "area": "general", "kind": "ishonchnoma", "title": "Ishonchnoma (oddiy yozma)",
        "description": "Vakilga hujjat topshirish yoki olish vakolati. Ba'zi harakatlar uchun notarial tasdiq kerak.",
        "law_refs": [],
        "fields": _person("principal", "Ishonch bildiruvchi") + [
            F(name="agent_name", label="Vakil F.I.Sh.", type="text", required=True),
            F(name="powers", label="Vakolatlar", type="textarea", required=True),
            F(name="valid_until", label="Amal qilish muddati", type="date", required=True),
        ],
        "rules": [],
        "body": """ISHONCHNOMA

Men, {{principal_name}} ({{principal_address}}, tel.: {{principal_phone}}), {{agent_name}}ga quyidagi vakolatlarni beraman:
{{powers}}

Ishonchnoma {{valid_until}} gacha amal qiladi.

Sana: ____________        Imzo: ____________"""
    },
]

for _t in TEMPLATES:
    _t["body"] = _t["body"] + FOOTER
