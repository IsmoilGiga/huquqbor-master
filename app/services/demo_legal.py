"""DEMO bilim bazasi. DIQQAT: bu matnlar qonunning rasmiy matni EMAS — loyihalash va sinov uchun oddiy tilda yozilgan
qisqa ko'chirmalar. Modda raqamlari shartli. Haqiqiy matnlar Lex.uz importidan (F-3.1, OQ-05) keyin almashtiriladi va
legal QA (advokat) tomonidan tekshiriladi. Har bir akt is_demo=True bilan belgilanadi va interfeysda 'demo' ko'rinadi."""

LEX_SEARCH = "https://lex.uz/uz/search/nat?query="

ACTS = [
    {
        "key": "labor", "kind": "kodeks", "area": "labor", "title": "Mehnat kodeksi — demo ko'chirma",
        "short_title": "Mehnat kodeksi (demo)", "source_url": LEX_SEARCH + "Mehnat%20kodeksi",
        "versions": [{"valid_from": "2023-04-30", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Mehnat shartnomasini ish beruvchi tashabbusi bilan bekor qilish",
             "Ish beruvchi mehnat shartnomasini faqat qonunda nazarda tutilgan asoslar bo'yicha bekor qilishi mumkin. "
             "Xodim mehnat shartnomasi bekor qilinishi haqida oldindan yozma ravishda ogohlantiriladi. "
             "Ishdan bo'shatish to'g'risidagi buyruqda bekor qilish asosi va ogohlantirish sanasi ko'rsatiladi."),
            ("2", "Ishdan bo'shatilganda hisob-kitob",
             "Mehnat shartnomasi bekor qilinganda xodimga tegishli barcha summalar, shu jumladan ishlangan davr uchun "
             "ish haqi va foydalanilmagan mehnat ta'tili uchun kompensatsiya ishdan bo'shatilgan kuni to'lanadi. "
             "Hisob-kitob kechiktirilsa, xodim mehnat inspeksiyasiga yoki sudga murojaat qilishi mumkin."),
            ("3", "Ishga tiklash to'g'risidagi nizolar bo'yicha murojaat muddati",
             "Ishdan bo'shatish to'g'risidagi nizolar bo'yicha xodim bo'shatish to'g'risidagi buyruq nusxasi "
             "topshirilgan kundan boshlab bir oy ichida sudga murojaat qilishi mumkin. "
             "Muddat uzrli sabab bilan o'tkazib yuborilgan bo'lsa, sud uni tiklashi mumkin."),
            ("4", "Ish haqini to'lash",
             "Ish haqi mehnat shartnomasida va ichki hujjatlarda belgilangan muddatlarda, kamida oyiga bir marta "
             "to'lanadi. Ish haqi to'lash kechiktirilgan har bir kun uchun ish beruvchi xodim oldida javobgar bo'ladi."),
            ("5", "Mehnat nizolarini ko'rib chiqish",
             "Yakka tartibdagi mehnat nizolari mehnat nizolari komissiyasida yoki bevosita sudda ko'rib chiqiladi. "
             "Xodim ish haqini undirish to'g'risidagi talab bilan sudga murojaat qilganda davlat bojini to'lashdan ozod etiladi."),
            ("6", "Sinov muddati",
             "Ishga qabul qilishda xodimni sinash sharti mehnat shartnomasida ko'rsatiladi. "
             "Sinov muddati qonunda belgilangan eng ko'p muddatdan oshmasligi kerak."),
        ]}],
    },
    {
        "key": "family", "kind": "kodeks", "area": "family", "title": "Oila kodeksi — demo ko'chirma",
        "short_title": "Oila kodeksi (demo)", "source_url": LEX_SEARCH + "Oila%20kodeksi",
        "versions": [{"valid_from": "1998-09-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Nikohni bekor qilish tartibi",
             "Er-xotinning umumiy voyaga yetmagan farzandlari bo'lmasa va ikkalasi rozi bo'lsa, nikoh fuqarolik holati "
             "dalolatnomalarini yozish organida bekor qilinishi mumkin. Voyaga yetmagan farzandlar bo'lsa yoki "
             "tomonlardan biri rozi bo'lmasa, nikoh sud tartibida bekor qilinadi."),
            ("2", "Voyaga yetmagan bolalarga aliment",
             "Ota-ona voyaga yetmagan farzandlarini ta'minlashi shart. Ixtiyoriy kelishuv bo'lmasa, aliment sud "
             "tartibida ota-onaning daromadidan ulush sifatida undiriladi. Aliment undirish to'g'risidagi da'vo "
             "istalgan vaqtda berilishi mumkin."),
            ("3", "Bolaning yashash joyini belgilash",
             "Ota-ona alohida yashasa, bolaning yashash joyi ularning kelishuvi bilan belgilanadi. "
             "Kelishuv bo'lmasa, nizo bolaning manfaatlarini va uning fikrini hisobga olgan holda sud tomonidan hal qilinadi."),
            ("4", "Er-xotinning umumiy mol-mulki",
             "Nikoh davomida orttirilgan mol-mulk er-xotinning umumiy mulki hisoblanadi. "
             "Nikoh bekor qilinganda umumiy mol-mulk kelishuv bo'yicha yoki sud tartibida teng taqsimlanadi."),
        ]}],
    },
    {
        "key": "housing", "kind": "kodeks", "area": "housing", "title": "Fuqarolik kodeksi (mulk ijarasi) — demo ko'chirma",
        "short_title": "FK, ijara (demo)", "source_url": LEX_SEARCH + "Fuqarolik%20kodeksi%20ijara",
        "versions": [{"valid_from": "1997-03-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Turar joy ijarasi shartnomasining shakli",
             "Turar joy ijarasi shartnomasi yozma shaklda tuziladi. Shartnomada ijara haqi, to'lov muddati, "
             "shartnoma muddati va tomonlarning majburiyatlari ko'rsatiladi."),
            ("2", "Ijara shartnomasini muddatidan oldin bekor qilish",
             "Ijaraga beruvchi shartnomani muddatidan oldin bekor qilmoqchi bo'lsa, ijarachini kamida bir oy oldin "
             "yozma ravishda ogohlantirishi kerak. Ijarachini ogohlantirmasdan uydan chiqarib yuborish mumkin emas; "
             "nizo sud tartibida hal qilinadi."),
            ("3", "Garov puli (depozit) qaytarilishi",
             "Shartnoma tugagach, ijarachi mol-mulkni qabul qilingan holatda qaytarsa, garov puli to'liq qaytariladi. "
             "Ijaraga beruvchi garov pulidan faqat isbotlangan zarar miqdorida ushlab qolishi mumkin."),
            ("4", "Kommunal to'lovlar",
             "Kommunal xizmatlar uchun to'lovni kim amalga oshirishi shartnomada belgilanadi. "
             "Shartnomada ko'rsatilmagan bo'lsa, foydalanilgan xizmatlar uchun ijarachi to'laydi."),
        ]}],
    },
    {
        "key": "consumer", "kind": "qonun", "area": "consumer",
        "title": "Iste'molchilarning huquqlarini himoya qilish to'g'risidagi qonun — demo ko'chirma",
        "short_title": "Iste'molchilar huquqlari (demo)", "source_url": LEX_SEARCH + "iste%27molchilarning%20huquqlarini",
        "versions": [
            {"valid_from": "2020-01-01", "valid_to": "2025-03-01", "label": "2020 tahriri (demo)", "articles": [
                ("1", "Sifatsiz tovarni qaytarish",
                 "Iste'molchi sifatsiz tovar aniqlanganda sotuvchidan uni almashtirishni yoki pulini qaytarishni talab "
                 "qilishga haqli. Talab tovar topshirilgan kundan boshlab 10 kun ichida qo'yilishi mumkin."),
                ("2", "Kafolat muddatida ta'mirlash",
                 "Kafolat muddati ichida aniqlangan nuqson sotuvchi yoki ishlab chiqaruvchi hisobidan bepul bartaraf etiladi."),
                ("3", "Iste'molchi talabini qondirish muddati",
                 "Sotuvchi iste'molchining pulni qaytarish to'g'risidagi talabini talab qo'yilgan kundan boshlab "
                 "7 kun ichida qondirishi kerak."),
            ]},
            {"valid_from": "2025-03-01", "label": "Amaldagi tahrir (demo)", "articles": [
                ("1", "Sifatsiz tovarni qaytarish",
                 "Iste'molchi sifatsiz tovar aniqlanganda sotuvchidan uni almashtirishni yoki pulini qaytarishni talab "
                 "qilishga haqli. Talab tovar topshirilgan kundan boshlab 14 kun ichida qo'yilishi mumkin."),
                ("2", "Kafolat muddatida ta'mirlash",
                 "Kafolat muddati ichida aniqlangan nuqson sotuvchi yoki ishlab chiqaruvchi hisobidan bepul bartaraf etiladi."),
                ("3", "Iste'molchi talabini qondirish muddati",
                 "Sotuvchi iste'molchining pulni qaytarish to'g'risidagi talabini talab qo'yilgan kundan boshlab "
                 "7 kun ichida qondirishi kerak."),
                ("4", "Masofadan (onlayn) savdo",
                 "Onlayn sotib olingan tovarni iste'molchi tovar topshirilgan kundan boshlab 7 kun ichida sababsiz "
                 "qaytarishi mumkin, agar tovar ishlatilmagan va tashqi ko'rinishi saqlangan bo'lsa."),
            ]},
        ],
    },
    {
        "key": "business", "kind": "kodeks", "area": "business", "title": "Fuqarolik kodeksi (shartnomalar) — demo ko'chirma",
        "short_title": "FK, shartnomalar (demo)", "source_url": LEX_SEARCH + "Fuqarolik%20kodeksi%20shartnoma",
        "versions": [{"valid_from": "1997-03-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Shartnomani bir tomonlama o'zgartirishga yo'l qo'yilmasligi",
             "Majburiyatni bajarishdan bir tomonlama bosh tortish va shartnoma shartlarini bir tomonlama o'zgartirishga, "
             "qonun yoki shartnomada nazarda tutilgan hollardan tashqari, yo'l qo'yilmaydi."),
            ("2", "Neustoyka (jarima, penya)",
             "Neustoyka — majburiyat bajarilmagan yoki lozim darajada bajarilmagan hollarda qarzdor to'lashi shart "
             "bo'lgan pul summasi. Neustoyka miqdori zararga nisbatan haddan tashqari yuqori bo'lsa, sud uni kamaytirishi mumkin."),
            ("3", "Talabnoma (pretenziya) tartibi",
             "Shartnoma bo'yicha nizoni sudga oshirishdan oldin talabnoma yuborish tartibi shartnomada yoki qonunda "
             "nazarda tutilgan bo'lsa, talabnoma yozma ravishda yuboriladi va unga belgilangan muddatda javob beriladi."),
            ("4", "Pul majburiyatini bajarishni kechiktirish",
             "Pul majburiyatini bajarish kechiktirilgan bo'lsa, qarzdor kechiktirilgan summa uchun javobgar bo'ladi. "
             "Kreditor yetkazilgan zararni va shartnomada belgilangan neustoykani undirishni talab qilishi mumkin."),
        ]}],
    },
    {
        "key": "procedure", "kind": "kodeks", "area": "procedure", "title": "Fuqarolik protsessual kodeksi — demo ko'chirma",
        "short_title": "FPK (demo)", "source_url": LEX_SEARCH + "Fuqarolik%20protsessual%20kodeksi",
        "versions": [{"valid_from": "2018-04-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Apellyatsiya shikoyati berish muddati",
             "Birinchi instansiya sudining hal qiluv qaroriga apellyatsiya shikoyati qaror qabul qilingan kundan "
             "boshlab bir oy ichida berilishi mumkin."),
            ("2", "Da'vo arizasining mazmuni",
             "Da'vo arizasida sud nomi, da'vogar va javobgar haqidagi ma'lumotlar, talablar, ularga asos bo'lgan holatlar "
             "va dalillar ko'rsatiladi. Arizaga davlat boji to'langanligini tasdiqlovchi hujjat ilova qilinadi."),
            ("3", "Elektron murojaat",
             "Da'vo arizasi va boshqa hujjatlar sudga elektron shaklda, shu jumladan sudlarning yagona elektron "
             "tizimi orqali yuborilishi mumkin."),
        ]}],
    },
    {
        "key": "criminal", "kind": "kodeks", "area": "criminal", "title": "Jinoyat-protsessual kodeksi (ushlab turilgan shaxs huquqlari) — demo ko'chirma",
        "short_title": "JPK (demo)", "source_url": LEX_SEARCH + "Jinoyat-protsessual%20kodeksi",
        "versions": [{"valid_from": "1995-04-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Ushlab turilgan shaxsning huquqlari",
             "Ushlab turilgan shaxs ushlab turish sababini bilish, himoyachiga ega bo'lish va o'z yaqinlariga "
             "ushlab turilgani haqida xabar berish huquqiga ega. Ushlab turilgan shaxs ko'rsatuv berishdan bosh tortishi mumkin."),
            ("2", "Himoyachining ishtiroki",
             "Himoyachi ushlab turilgan paytdan boshlab ishda ishtirok etishga haqli. "
             "Shaxsning himoyachi olishga mablag'i bo'lmasa, himoyachi qonunda nazarda tutilgan hollarda davlat hisobidan tayinlanadi."),
        ]}],
    },
    {
        "key": "legal_aid", "kind": "qonun", "area": "legal_aid",
        "title": "Davlat hisobidan yuridik yordam ko'rsatish to'g'risidagi qonun — demo ko'chirma",
        "short_title": "Davlat yuridik yordami (demo)", "source_url": LEX_SEARCH + "davlat%20hisobidan%20yuridik%20yordam",
        "versions": [{"valid_from": "2023-06-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Davlat hisobidan yuridik yordam olish huquqi",
             "Qonunda belgilangan toifadagi shaxslar, jumladan kam ta'minlangan oilalar a'zolari, nogironligi bo'lgan "
             "shaxslar va tazyiq hamda zo'ravonlikdan jabrlanganlar davlat hisobidan yuridik yordam olishi mumkin."),
            ("2", "Murojaat tartibi",
             "Davlat hisobidan yuridik yordam olish uchun ariza adliya organlariga yoki tegishli axborot tizimi orqali "
             "beriladi. Arizaga toifani tasdiqlovchi hujjat ilova qilinadi."),
        ]}],
    },
    {
        "key": "advocacy", "kind": "qonun", "area": "advocacy", "title": "Advokatura to'g'risidagi qonun — demo ko'chirma",
        "short_title": "Advokatura (demo)", "source_url": "https://lex.uz/acts/-54503",
        "versions": [{"valid_from": "1997-01-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Yuridik yordam ko'rsatish to'g'risidagi shartnoma",
             "Advokat yuridik yordamni mijoz bilan tuzilgan yozma shartnoma asosida ko'rsatadi. "
             "Og'zaki maslahat berish va ariza yozish uchun shartnoma talab etilmasligi mumkin."),
            ("2", "Advokatlik siri",
             "Advokat mijozdan olgan ma'lumotlarni oshkor qilmaslikka majbur. Advokatlik siri qonun bilan himoya qilinadi."),
            ("3", "Advokat faoliyatining cheklovlari",
             "Advokat ilmiy, pedagogik va ijodiy faoliyatdan tashqari haq to'lanadigan boshqa ish bilan shug'ullanishi mumkin emas. "
             "Advokat mehnatiga haq advokatlik tuzilmasiga tushgan mablag'dan to'lanadi."),
        ]}],
    },
    {
        "key": "plenum_labor", "kind": "plenum", "area": "labor",
        "title": "Oliy sud Plenumining mehnat nizolari bo'yicha qarori — demo ko'chirma",
        "short_title": "Plenum, mehnat (demo)", "source_url": LEX_SEARCH + "Plenum%20mehnat", "is_official": True,
        "versions": [{"valid_from": "2019-01-01", "label": "Amaldagi tahrir (demo)", "articles": [
            ("1", "Ishga tiklash ishlarini ko'rishda sudlar e'tibori",
             "Sudlar ishdan bo'shatish qonuniyligini tekshirishda ish beruvchi xodimni oldindan ogohlantirganini va "
             "bo'shatish asosi buyruqda to'g'ri ko'rsatilganini aniqlashi lozim."),
        ]}],
    },
]

HOLIDAYS = [
    ("2026-03-20", "Ramazon hayiti (taxminiy)", True), ("2026-05-27", "Qurbon hayiti (taxminiy)", True),
    ("2027-03-10", "Ramazon hayiti (taxminiy)", True), ("2027-05-17", "Qurbon hayiti (taxminiy)", True),
]

RULES = [
    {"code": "labor_reinstatement", "area": "labor", "title": "Ishga tiklash bo'yicha sudga murojaat",
     "trigger": "Bo'shatish to'g'risidagi buyruq nusxasi topshirilgan kun", "period": 1, "unit": "month",
     "act": "labor", "article_no": "3", "norm_ref": "Mehnat kodeksi (demo), 3-modda — legal QA tekshiradi",
     "keywords": ["ishga tikla", "bo'shat", "ishdan chiqar", "увол"]},
    {"code": "consumer_return", "area": "consumer", "title": "Sifatsiz tovarni qaytarish talabi",
     "trigger": "Tovar topshirilgan kun", "period": 14, "unit": "day", "act": "consumer", "article_no": "1",
     "norm_ref": "Iste'molchilar huquqlari (demo), 1-modda", "keywords": ["qaytar", "almashtir", "nuqson", "brak"]},
    {"code": "consumer_online_return", "area": "consumer", "title": "Onlayn xaridni sababsiz qaytarish",
     "trigger": "Tovar topshirilgan kun", "period": 7, "unit": "day", "act": "consumer", "article_no": "4",
     "norm_ref": "Iste'molchilar huquqlari (demo), 4-modda", "keywords": ["onlayn", "internet do'kon"]},
    {"code": "civil_appeal", "area": "procedure", "title": "Apellyatsiya shikoyati",
     "trigger": "Hal qiluv qarori qabul qilingan kun", "period": 1, "unit": "month", "act": "procedure", "article_no": "1",
     "norm_ref": "FPK (demo), 1-modda", "keywords": ["apellyatsiya", "hal qiluv", "sud qarori"]},
    {"code": "housing_notice", "area": "housing", "title": "Ijarachini ogohlantirish muddati",
     "trigger": "Yozma ogohlantirish olingan kun", "period": 1, "unit": "month", "act": "housing", "article_no": "2",
     "norm_ref": "FK, ijara (demo), 2-modda", "keywords": ["chiqarib", "ko'chirib", "ogohlantir"]},
    {"code": "consumer_refund_reply", "area": "consumer", "title": "Sotuvchi pulni qaytarishi muddati",
     "trigger": "Talab qo'yilgan kun", "period": 7, "unit": "day", "act": "consumer", "article_no": "3",
     "norm_ref": "Iste'molchilar huquqlari (demo), 3-modda", "keywords": ["pulni qaytar"]},
]
