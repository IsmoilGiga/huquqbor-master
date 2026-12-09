import { CURRENT } from "./i18n";
export const AREAS = {
  labor: "Mehnat", family: "Oila", housing: "Uy-joy va ijara", consumer: "Iste'molchi huquqlari",
  business: "Biznes shartnomalari", civil: "Fuqarolik", procedure: "Sud va protsess", criminal: "Ushlanish va jinoyat ishi",
  legal_aid: "Davlat yuridik yordami", advocacy: "Advokatura", general: "Umumiy",
};
export const URGENCY = {
  U0: "Axborot", U1: "Muddat bor", U2: "72 soat ichida", U3: "Darhol",
};
export const CONFIDENCE = {
  verified: { label: "Manbalar tekshirildi", cls: "ok" },
  partial: { label: "Qisman tasdiqlangan", cls: "warn" },
  not_found: { label: "Manba topilmadi", cls: "" },
  under_review: { label: "Qayta ko'rilmoqda", cls: "warn" },
};
export const LANGS = { uz: "O‘zbekcha", ru: "Русский", en: "English" };
// Backend qaytaradigan holat kodlari -> o'zbekcha yorliq (ekranda t() bilan tarjima qilinadi)
export const STATUS = {
  pending: "Kutilmoqda", published: "E'lon qilingan", rejected: "Rad etilgan", approved: "Tasdiqlangan", changes: "O'zgartirish so'radi",
  verified: "Tasdiqlangan", unverified: "Tekshirilmagan", suspended: "To'xtatilgan", paid: "To'landi", refunded: "Qaytarildi",
  partially_refunded: "Qisman qaytarildi", failed: "Xato", cancelled: "Bekor", created: "Yaratildi", draft: "Qoralama", active: "Faol",
};
export const st = (code) => STATUS[code] || code;
export const MODES = { video: "Video", phone: "Telefon", chat: "Chat", office: "Ofisda" };

export const localeTag = () => CURRENT.lang === "ru" ? "ru-RU" : CURRENT.script === "cyrl" ? "uz-Cyrl-UZ" : "uz-Latn-UZ";

export function money(n) {
  if (n === null || n === undefined) return "—";
  const som = CURRENT.lang === "ru" ? "сум" : CURRENT.script === "cyrl" ? "сўм" : "so‘m";
  return `${Number(n).toLocaleString(localeTag())} ${som}`;
}
export function dt(v, opts = { dateStyle: "medium", timeStyle: "short" }) {
  if (!v) return "—";
  try { return new Intl.DateTimeFormat(localeTag(), { timeZone: "Asia/Tashkent", ...opts }).format(new Date(v)); } catch { return v; }
}
export const d = (v) => dt(v, { day: "2-digit", month: "2-digit", year: "numeric" });
export const hm = (v) => dt(v, { hour: "2-digit", minute: "2-digit" });
export function initials(name = "") {
  return name.split(/\s+/).filter(Boolean).slice(0, 2).map((w) => w[0]).join("").toUpperCase() || "?";
}
export function daysLeft(date) {
  const t = new Date(); t.setHours(0, 0, 0, 0);
  return Math.round((new Date(date) - t) / 86400000);
}
export function plural(n, word) { return `${n} ${word}`; }
export function tashkentDayKey(v) {
  return new Intl.DateTimeFormat("en-CA", { timeZone: "Asia/Tashkent" }).format(new Date(v));
}

export const WEEKDAYS = ["Ya", "Du", "Se", "Ch", "Pa", "Ju", "Sh"];
export const MONTHS = ["Yanvar", "Fevral", "Mart", "Aprel", "May", "Iyun", "Iyul", "Avgust", "Sentabr", "Oktabr", "Noyabr", "Dekabr"];
