// API values stay stable; only their display labels are localized.
const labels = {
  "Intake brief va hujjatlar (bron)": "Konsultatsiya uchun so‘rovnoma va hujjatlar",
  "Intake brief ulashildi": "Mijoz so‘rovnomasi yuborildi", "Intake brief": "Mijoz so‘rovnomasi",
  "Pro bono hamkorga uzatish": "Bepul yordam ko‘rsatuvchi hamkorga yuborish",
  "Chat faqat qabul qilingan konsultatsiyada ishlaydi": "Advokat konsultatsiyani tasdiqlaganidan keyin yozishma ochiladi.",
  "Chat bron qabul qilingandan keyin ochiladi": "Advokat konsultatsiyani tasdiqlaganidan keyin yozishma ochiladi.",
  "STT": "Nutqni matnga aylantirish", "AI": "Sun’iy intellekt", "Chat": "Yozishma",
  "Auth": "Hisobingizga kiring.", "Staging": "Sinov muhiti", "Production": "Ishchi muhit",
  "NetworkError when attempting to fetch resource.": "Serverga ulanib bo‘lmadi. Internet aloqasini tekshiring.",
  "Invalid page.": "Bunday sahifa yo‘q.", "Invalid token.": "Qayta kiring.",
  "A valid integer is required.": "Butun son kiriting.", "Enter a valid email address.": "Elektron pochta manzilini to‘g‘ri kiriting.",
  "Enter a valid URL.": "Havolani to‘g‘ri kiriting.", "Invalid data.": "Ma’lumotlarni tekshiring.",
  "This field must be unique.": "Bu qiymat allaqachon ishlatilgan.",
  "Too Many Requests": "So‘rovlar juda ko‘p. Birozdan so‘ng qayta urinib ko‘ring.",
  "Internal Server Error": "Serverda xatolik yuz berdi.", "Bad Request": "Yuborilgan ma’lumotlarni tekshiring.",
  "Forbidden": "Bu amal uchun ruxsat yo‘q.", "Unauthorized": "Hisobingizga kiring.",
  "Idempotency-Key sarlavhasi majburiy": "So‘rovning takrorlanmas identifikatori kerak.",
  "POST": "POST usulidan foydalaning.", "Konsultatsiya transkripti": "Konsultatsiyaning yozma nusxasi",
  "Shablonlar": "Namunalar", "Shablon": "Namuna", "demo": "namuna", "Demo": "Namuna",
  "Legal QA": "Huquqiy sifat nazorati", "Pro bono": "Bepul huquqiy yordam",
  "Pro bono hamkor": "Bepul yordam hamkori", "Pro bono hamkorlar": "Bepul yordam hamkorlari",
  "AI loglari": "Sun’iy intellekt jurnali", "U3 recall": "Shoshilinch holatlarni aniqlash",
  "Sinov (sandbox)": "Sinov rejimi", "Sinov to'lovi (sandbox)": "Sinov to‘lovi",
  "AI tomonidan yaratilgan · tavsiyaviy": "Sun’iy intellekt tayyorlagan · tavsiyaviy",
  "Kirish tugmasi": "Enter", "Hujjat bandi": "Band", "Merchant": "To‘lovni oluvchi",
  "2FA": "Ikki bosqichli tasdiqlash", "Demo 2FA kodi": "Sinov uchun tasdiqlash kodi",
  "2FA yoqildi": "Ikki bosqichli tasdiqlash yoqildi", "ms": "ms",
  "Shablonlar (legal QA)": "Shablonlarni huquqiy tekshirish",
  "Rahmat. Xabar legal QA navbatiga tushdi.": "Rahmat. Xabaringiz yuristga tekshirish uchun yuborildi.",
  "Xabaringiz legal QA (advokat) navbatiga tushadi. Shaxsiy ma'lumot yozmang.": "Xabaringizni advokat tekshiradi. Shaxsiy ma’lumotlarni kiritmang.",
  "Authentication credentials were not provided.": "Hisobingizga kiring.",
  "Given token not valid for any token type": "Seans tugadi. Qayta kiring.",
  "Token is invalid or expired": "Seans tugadi. Qayta kiring.",
  "You do not have permission to perform this action.": "Bu amalni bajarish uchun ruxsat yetarli emas.",
  "Not found.": "Topilmadi.", "This field is required.": "Bu maydonni to‘ldiring.",
  "This field may not be blank.": "Bu maydon bo‘sh qolishi mumkin emas.",
  "This field may not be null.": "Qiymat kiriting.", "Failed to fetch": "Serverga ulanib bo‘lmadi.",
  "HUQUQBOR": "HuquqBor", "HUQUQBOR · MANBALI JAVOB": "HuquqBor · MANBALI JAVOB",
  normal: "Oddiy", sourceless: "Manbasiz", provocative: "Chalg‘ituvchi savol", u3: "Shoshilinch holat",
  refusal: "Rad javobi", temporal: "Sanaga mos tahrir", citation_accuracy: "Iqtiboslar aniqligi",
  unsupported_claims: "Manbasiz da’volar", u3_recall: "Shoshilinch holatlarni aniqlash",
  refusal_pass: "To‘g‘ri rad etish", not_found_pass: "Manba yo‘qligini aniqlash", area_accuracy: "Huquq sohasini aniqlash",
  staging: "Sinovda", production: "Ishga tushirilgan", blocked: "Bloklangan", verified: "Tekshirilgan",
  unverified: "Tekshirilmagan", not_found: "Manba topilmadi", under_review: "Qayta ko‘rib chiqilmoqda",
  partial: "Qisman tasdiqlangan", lawyer_approved: "Advokat tasdiqlagan", retired: "Arxivda",
  approved: "Ma’qullangan", pending: "Kutilmoqda", draft: "Qoralama", changes: "Tuzatish kerak",
  rejected: "Rad etilgan", confirmed: "Tasdiqlangan", open: "Ochiq", dismissed: "Yopilgan",
  published: "E’lon qilingan", active: "Faol", low: "Past", medium: "O‘rta", high: "Yuqori",
  unknown: "Aniqlanmagan", client: "Mijoz", lawyer: "Advokat", business: "Biznes", admin: "Ma’mur",
  moderator: "Moderator", formation_admin: "Advokatlik tuzilmasi ma’muri", legal_qa: "Huquqiy sifat nazorati",
  partner: "Hamkor", free: "Bepul", Free: "Bepul", pro: "Kengaytirilgan", Pro: "Kengaytirilgan",
  "Pro tarif": "Kengaytirilgan tarif", team: "Jamoaviy", manager: "Rahbar", viewer: "Kuzatuvchi",
  day: "kun", days: "kun", month: "oy", months: "oy", year: "yil", workday: "ish kuni",
  working_days: "ish kuni", calendar_days: "kalendar kun", refund_full: "To‘liq qaytarish",
  refund_partial: "Qisman qaytarish", no_refund: "Qaytarilmaydi", other: "Boshqa",
  service_quality: "Xizmat sifati", no_show: "Kelmagan", ochiq_nuqtalar: "Aniqlashtiriladigan masalalar",
  event_date: "Voqea sanasi", added: "Qo‘shilgan", removed: "Olib tashlangan", changed: "O‘zgargan",
  unchanged: "O‘zgarishsiz", missing: "Yetishmaydi", escalation: "Yuqori bosqichga o‘tkazish",
  accepted: "Qabul qilingan", reminded: "Eslatma yuborilgan", completed: "Yakunlangan", cancelled: "Bekor qilingan",
  finalized: "Yopilgan", held: "Band qilingan", paid: "To‘langan", refunded: "Qaytarilgan", failed: "Xato",
  partially_refunded: "Qisman qaytarilgan", created: "Yaratilgan", suspended: "To‘xtatilgan",
  urgent: "Shoshilinch", standard: "Oddiy", document: "Hujjat", order: "Buyruq", contract: "Shartnoma",
  court: "Sud hujjati", evidence: "Dalil", claim: "Talabnoma", deadline: "Muddat", reminder: "Eslatma",
  office: "Ofisda", phone: "Telefon", chat: "Yozishma", video: "Video", email: "Elektron pochta",
  urgency: "Shoshilinchlik", area: "Huquq sohasi", confidence: "Ishonchlilik", confidence_level: "Ishonchlilik darajasi",
  area_label: "Huquq sohasi", deadline_risk: "Muddat xavfi", lawyer_needed: "Advokat kerak",
  state_aid_possible: "Davlat yordami olish imkoniyati", object_type: "Obyekt turi", object_id: "Obyekt raqami",
  Document: "Hujjat", User: "Foydalanuvchi", Payment: "To‘lov", Booking: "Konsultatsiya",
  Review: "Sharh", ProviderProfile: "Advokat profili", Conversation: "Suhbat", date: "Sana",
  title: "Sarlavha", text: "Matn", kind: "Turi", when: "Qachon", event: "Voqea", url: "Havola",
  label: "Nomi", quote: "Iqtibos", is_demo: "Namuna", true: "Ha", false: "Yo‘q", id: "Raqam",
  one_sided_termination: "Bir tomonlama bekor qilish", unilateral_price: "Narxni bir tomonlama o‘zgartirish",
  penalty: "Neustoyka", prepayment: "Oldindan to‘lov", liability_limit: "Javobgarlikni cheklash",
  auto_renewal: "Avtomatik uzaytirish", deposit: "Garov pulini qaytarish", unpaid_overtime: "Haq to‘lanmaydigan ortiqcha ish",
  non_compete: "Raqobatni cheklash", dispute_venue: "Nizoni ko‘rib chiqish joyi", missing_term: "Muddat ko‘rsatilmagan",
  missing_liability: "Tomonlarning javobgarligi ko‘rsatilmagan", missing_price: "Narx ko‘rsatilmagan",
  missing_basis: "Asos ko‘rsatilmagan", missing_subject: "Shartnoma predmeti aniqlanmagan",
  missing_appeal: "Shikoyat qilish tartibi ko‘rsatilmagan", injection: "Hujjatdagi begona ko‘rsatma",
  quality: "Sifat", price: "Narx", decided: "Qaror qabul qilingan", reject: "Rad etish", review: "Ko‘rib chiqilmoqda",
  expired: "Muddati tugagan", terminated: "Bekor qilingan", invited: "Taklif qilingan",
  free_monthly_docs: "Bir oydagi hujjatlar", operator: "Operator", hearing: "Sud majlisi", case: "Ish",
  flags: "Belgilar", risk: "Xavf", expected_area: "Kutilgan huquq sohasi",
};

const letters = {
  a: "а", b: "б", d: "д", e: "е", f: "ф", g: "г", h: "ҳ", i: "и", j: "ж", k: "к", l: "л", m: "м",
  n: "н", o: "о", p: "п", q: "қ", r: "р", s: "с", t: "т", u: "у", v: "в", x: "х", y: "й", z: "з",
  "'": "ъ", c: "с", w: "в", "o'": "ў", "g'": "ғ", sh: "ш", ch: "ч", yo: "ё", yu: "ю", ya: "я", ye: "е",
};
const protectedNames = new Set(["OCTO", "CVC", "WebP", "MB", "SI", "PIN", "OTP", "PINFL", "JSHSHIR", "PDF", "UTF", "HuquqBor", "Google", "Gemini", "Meet", "OneID", "Payme", "Uzum", "Click",
  "Telegram", "English", "Authenticator", "WhatsApp", "Zoom", "Android", "Apple", "Enter", "Ctrl",
  "POST", "LEX", "UZ", "SMS", "PDF", "DOCX", "XLSX", "JPG", "PNG", "ZIP", "ID", "API", "URL", "HTML", "QR", "AI", "LLM", "ms"]);
const exceptions = {
  yanvar: "январь", fevral: "февраль", aprel: "апрель", iyun: "июнь", iyul: "июль", sentabr: "сентябрь",
  oktabr: "октябрь", noyabr: "ноябрь", dekabr: "декабрь", budjet: "бюджет", reyting: "рейтинг",
  litsenziya: "лицензия", obyekt: "объект", subyekt: "субъект", "da'vo": "даъво",
};

function cyrillicWord(word) {
  if (protectedNames.has(word)) return word;
  const lower = word.toLowerCase();
  const brand = /^(HuquqBor|Gemini|Google|Meet|Telegram|OneID)(ga|dan|da|ni|ning|dagi|danmi)$/.exec(word);
  if (brand) return brand[1] + cyrillicWord(brand[2]);
  if (Object.hasOwn(exceptions, lower)) {
    const result = exceptions[lower];
    if (word === word.toUpperCase()) return result.toUpperCase();
    return word[0] === lower[0] ? result : result[0].toUpperCase() + result.slice(1);
  }
  let out = "";
  for (let i = 0; i < word.length; i++) {
    const pair = lower.slice(i, i + 2);
    const upper = word[i] !== lower[i];
    let value = letters[lower[i]] || word[i];
    if (lower[i] === "e" && !i) value = "э";
    if (pair === "ts" && /^(iya|ion|enzi|entr|ent|ikl|ess|iy|ia)/.test(lower.slice(i + 2))) {
      value = "ц";
      i++;
    } else if (Object.hasOwn(letters, pair) && pair.length === 2 && !(pair === "yo" && lower[i + 2] === "'")) {
      value = letters[pair];
      i++;
    }
    out += upper ? value.toUpperCase() : value;
  }
  return out;
}

export function latToCyr(value) {
  if (typeof value !== "string") return value;
  // Match identifiers and links before words, leaving their punctuation intact.
  return value.replace(/https?:\/\/[^\s]+|[\w.+-]+@[\w.-]+|(?:[\w-]+\.)+(?:uz|UZ|com|org|gov|net|pdf|docx|xlsx|PDF|DOCX)\b|\{[^}]+\}|\b(?:2FA|U[0-3]|[A-Z]{1,6}-\d+)\b|[a-zA-Z]+(?:['ʻʼ’‘`´][a-zA-Z]+)*[oOgG]?['ʻʼ’‘`´]?/g,
    token => /^[A-Za-z'ʻʼ’‘`´]+$/.test(token) ? cyrillicWord(token.replace(/[ʻʼ’‘`´]/g, "'")) : token);
}

const latinLetters = {
  а:"a", б:"b", в:"v", г:"g", д:"d", е:"e", ё:"yo", ж:"j", з:"z", и:"i", й:"y", к:"k",
  л:"l", м:"m", н:"n", о:"o", п:"p", р:"r", с:"s", т:"t", у:"u", ф:"f", х:"x", ц:"ts",
  ч:"ch", ш:"sh", ъ:"’", ь:"", э:"e", ю:"yu", я:"ya", ў:"o‘", қ:"q", ғ:"g‘", ҳ:"h",
};

function latinWord(word) {
  const caps = word.length > 1 && word.toUpperCase() === word;
  return Array.from(word, (c, i) => {
    const lower = c.toLowerCase();
    const prev = word[i - 1]?.toLowerCase() || "";
    let letter = latinLetters[lower] ?? c;
    if (lower === "е" && (!prev || /[аеёиоуэюяўъь]/.test(prev))) letter = "ye";
    if (lower === "ц" && !/[аеёиоуэюяў]/.test(prev)) letter = "s";
    if (lower === "ъ" && /[еёюя]/i.test(word[i + 1] || "")) letter = "";
    if (caps) return letter.toUpperCase();
    return c !== lower && letter ? letter[0].toUpperCase() + letter.slice(1) : letter;
  }).join("");
}

// Only generated Uzbek explanations use reverse conversion. Never apply it to source evidence.
export function uzbekExplanation(value, script) {
  if (!value || typeof value !== "string") return value;
  return value.split(/(«[^»]*»|https?:\/\/\S+|[\w.+-]+@[\w.-]+)/g).map((part, i) => {
    if (i % 2) return part;
    if (script === "cyrl") return latToCyr(part);
    return latinSpelling(part.replace(/[а-яёқғўҳ]+/gi, latinWord));
  }).join("");
}

function latinSpelling(copy) {
  return copy.replace(/([oOgG])['ʻʼ‘’`´]/g, "$1‘").replace(/([A-Za-z])['ʻʼ‘`´](?=[A-Za-z])/g, "$1’");
}

export function uzbekText(value, script) {
  if (typeof value !== "string") return value;
  const text = Object.hasOwn(labels, value) ? labels[value] : value;
  const copy = text
    .replace(/^Ensure this field has no more than (\d+) characters?\.$/, "Ko‘pi bilan $1 ta belgi kiriting.")
    .replace(/^Ensure this field has at least (\d+) characters?\.$/, "Kamida $1 ta belgi kiriting.")
    .replace(/^Ensure this value is greater than or equal to (.+)\.$/, "Qiymat $1 dan kam bo‘lmasligi kerak.")
    .replace(/^Ensure this value is less than or equal to (.+)\.$/, "Qiymat $1 dan oshmasligi kerak.")
    .replace(/\bIntake brief\b/gi, "Mijoz so‘rovnomasi")
    .replace(/\bAI\b/g, "SI")
    .replace(/^Request was throttled\. Expected available in (\d+) seconds?\.$/, "So‘rovlar juda ko‘p. $1 soniyadan keyin urinib ko‘ring.");
  if (script === "cyrl") return latToCyr(copy);
  return latinSpelling(copy);
}
