"""HuquqBor Telegram boti (aiogram 3): navigator (AI-01/02), ovozli savol (AI-20), shoshilinch ekran (U3),
advokat qidirish, muddatlar va akkauntni telefon orqali ulash. Bot Django ichida ishlaydi va xizmatlarni to'g'ridan
to'g'ri chaqiradi (API bilan bir xil qoidalar, audit va AI loglari)."""
from __future__ import annotations

import html as _html
import logging

from aiogram import Bot, F, Router
from aiogram.filters import Command, CommandStart
from aiogram.types import (CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup, KeyboardButton, Message,
                           ReplyKeyboardMarkup)
from asgiref.sync import sync_to_async
from django.conf import settings
from django.utils import timezone

log = logging.getLogger("huquqbor.bot")


class html:  # noqa: N801 — Telegram HTML uchun qisqa escape (apostrof o'zgarmaydi)
    @staticmethod
    def escape(s) -> str:
        return _html.escape(str(s or ""), quote=False)

router = Router()

BTN_ASK, BTN_SOS, BTN_LAWYER, BTN_DEADLINES, BTN_LINK, BTN_HELP = (
    "⚖️ Savol berish", "🆘 Shoshilinch yordam", "👩‍⚖️ Advokat topish", "📅 Muddatlarim", "🔗 Akkauntni ulash", "ℹ️ Yordam")
AREAS = [("labor", "Mehnat"), ("family", "Oila"), ("housing", "Ijara va uy-joy"), ("consumer", "Iste'molchi"),
         ("business", "Biznes"), ("criminal", "Jinoyat (himoya)")]
DISCLAIMER = "<i>AI tomonidan yaratilgan · tavsiyaviy. Bu advokat maslahati emas.</i>"


def main_kb() -> ReplyKeyboardMarkup:
    return ReplyKeyboardMarkup(resize_keyboard=True, keyboard=[
        [KeyboardButton(text=BTN_ASK), KeyboardButton(text=BTN_SOS)],
        [KeyboardButton(text=BTN_LAWYER), KeyboardButton(text=BTN_DEADLINES)],
        [KeyboardButton(text=BTN_LINK, request_contact=True), KeyboardButton(text=BTN_HELP)],
    ])


def web(path: str) -> str:
    return f"{settings.PUBLIC_URL.rstrip('/')}{path}"


# ------------------------------------------------------------------ sinxron yordamchilar (ORM)
@sync_to_async
def get_user(tg):
    from app.models.accounts import User
    user = User.objects.filter(telegram_id=tg.id).first()
    if user is None:
        user = User.objects.create_user(phone=f"tg{tg.id}", telegram_id=tg.id,
                                        full_name=" ".join(filter(None, [tg.first_name, tg.last_name]))[:150])
    return user


@sync_to_async
def link_phone(tg_id: int, phone: str, name: str) -> str:
    """Telegram tasdiqlagan kontakt bo'yicha telefon akkauntini ulaydi (birlashtiradi)."""
    from app.models.accounts import User, normalize_phone
    from app.services.infra import audit
    phone = normalize_phone(phone)
    temp = User.objects.filter(telegram_id=tg_id).first()
    target = User.objects.filter(phone=phone).first()
    if target and temp and target.pk != temp.pk:
        temp.telegram_id = None
        temp.save(update_fields=["telegram_id"])
        if temp.phone.startswith("tg") and not temp.conversations.exists():
            temp.is_active = False
            temp.save(update_fields=["is_active"])
    if target is None:
        target = temp or User.objects.create_user(phone=phone, full_name=name)
        target.phone = phone
    target.telegram_id = tg_id
    target.save()
    audit("auth.telegram_link", target, "Telegram akkaunt ulandi", actor=target, owner_id=target.pk)
    return target.display_name


@sync_to_async
def answer(user, text: str) -> dict:
    from app.services.answer import daily_limit_reached
    from app.views.navigator import ask
    if daily_limit_reached(user):
        return {"limit": True}
    conv, msg, result = ask(user, text, channel="telegram")
    result["message_id"] = msg.id
    return result


@sync_to_async
def emergency(lang="uz") -> dict:
    from app.services.answer import emergency_payload
    return emergency_payload(lang)


@sync_to_async
def lawyers(area: str | None) -> list[dict]:
    from app.services.marketplace import rank_providers
    out = []
    for r in rank_providers(area=area)["results"][:3]:
        p = r["provider"]
        out.append({"id": p.id, "name": p.user.display_name, "headline": p.headline, "rating": round(p.rating, 1),
                    "reviews_count": p.reviews_count, "price_from": r["min_price"], "reasons": r["reasons"]})
    return out


@sync_to_async
def deadlines(user) -> list:
    from app.models.cases import Deadline
    return list(Deadline.objects.filter(owner=user, done=False, due_at__gte=timezone.localdate())
                .order_by("due_at").values("title", "due_at", "estimated")[:8])


@sync_to_async
def feedback(user, message_id: int, kind: str) -> None:
    from app.models.navigator import AnswerFeedback, Message as Msg
    msg = Msg.objects.filter(pk=message_id, conversation__user=user).first()
    if msg:
        AnswerFeedback.objects.create(message=msg, user=user, kind=kind)


@sync_to_async
def transcribe(data: bytes) -> dict:
    from app.services.stt import transcribe as stt
    return stt(data)


# ------------------------------------------------------------------ formatlash
def render_answer(res: dict) -> tuple[str, InlineKeyboardMarkup]:
    tri = res.get("triage", {})
    lines = [f"<b>{html.escape(tri.get('area_label', ''))}</b> · shoshilinchlik: <b>{tri.get('urgency', 'U0')}</b>", "",
             html.escape(res["text"])]
    if res.get("claims"):
        lines += ["", "<b>Manbalar:</b>"]
        for c in res["claims"]:
            mark = "✅" if c["verified"] else "⚠️"
            demo = " (demo)" if c.get("is_demo") else ""
            lines.append(f"{mark} [{c['index'] + 1}] <a href=\"{html.escape(c['url'])}\">{html.escape(c['label'])}</a>{demo}")
    conf = {"verified": "🟢 manbalar tekshirildi", "partial": "🟡 qisman tasdiqlangan", "not_found": "⚪ manba topilmadi",
            "under_review": "🟠 qayta ko'rilmoqda"}.get(res.get("confidence"), "")
    lines += ["", conf, f"Tekshirilgan sana: {res.get('checked_at', '')}", DISCLAIMER]
    if tri.get("questions") and res.get("confidence") == "not_found":
        lines += ["", "<b>Aniqlashtiruvchi savollar:</b>"] + [f"• {html.escape(q)}" for q in tri["questions"]]
    mid = res.get("message_id", 0)
    rows = [[InlineKeyboardButton(text="👍 Foydali", callback_data=f"fb:helpful:{mid}"),
             InlineKeyboardButton(text="⚠️ Xato bor", callback_data=f"fb:error:{mid}")]]
    if tri.get("lawyer_needed") or res.get("confidence") != "verified":
        rows.append([InlineKeyboardButton(text="👩‍⚖️ Advokat tavsiyasi", callback_data=f"law:{tri.get('area', 'general')}")])
    rows.append([InlineKeyboardButton(text="🌐 Saytda davom etish", url=web("/app/navigator"))])
    return "\n".join(lines), InlineKeyboardMarkup(inline_keyboard=rows)


def render_emergency(p: dict) -> str:
    lines = [f"🆘 <b>{html.escape(p['title'])}</b>", "", f"📞 <b>{p['call']}</b> — favqulodda xizmat", ""]
    lines += [f"• {html.escape(r)}" for r in p["rights"]]
    lines += ["", html.escape(p["legal_aid"])]
    if p.get("duty_lawyers"):
        lines += ["", "<b>Shoshilinch qabul qiluvchi advokatlar:</b>"]
        lines += [f"• {html.escape(d['user__full_name'])}: {d['phone_public']}" for d in p["duty_lawyers"]]
    lines += ["", f"<i>{html.escape(p['note'])}</i>"]
    return "\n".join(lines)


# ------------------------------------------------------------------ handlerlar
@router.message(CommandStart())
async def start(m: Message):
    await get_user(m.from_user)
    await m.answer(
        "Assalomu alaykum! Men <b>HuquqBor</b> — huquqiy navigatorman.\n\n"
        "Vaziyatingizni oddiy so'z bilan yozing yoki ovozli xabar yuboring: sohani aniqlayman, manbali javob beraman "
        "va kerak bo'lsa tekshirilgan advokat tavsiya qilaman.\n\n"
        "⚠️ Hayotga xavf bo'lsa — darhol <b>112</b>.\n" + DISCLAIMER, reply_markup=main_kb())


@router.message(Command("help"))
@router.message(F.text == BTN_HELP)
async def help_(m: Message):
    await m.answer("<b>Qanday foydalaniladi</b>\n"
                   "1. Savolingizni yozing: masalan, «Meni ogohlantirmasdan ishdan bo'shatishdi».\n"
                   "2. Javobda har bir da'vo manbaga bog'langan — havolani bosib moddani o'qing.\n"
                   "3. «🔗 Akkauntni ulash» — telefon raqamingiz orqali sayt akkauntiga ulanadi va muddat eslatmalari shu yerga keladi.\n"
                   "4. Shaxsiy ma'lumotlarni (pasport, karta raqami) yozmang.\n\n"
                   f"Sayt: {web('/')}", disable_web_page_preview=True)


@router.message(F.text == BTN_ASK)
async def ask_hint(m: Message):
    await m.answer("Vaziyatni bir-ikki gap bilan yozing: nima bo'ldi, qachon va kim bilan nizo. Ovozli xabar ham mumkin 🎙")


@router.message(F.text == BTN_SOS)
@router.message(Command("sos"))
async def sos(m: Message):
    await m.answer(render_emergency(await emergency()))


@router.message(F.contact)
async def contact(m: Message):
    if m.contact.user_id != m.from_user.id:
        await m.answer("Faqat o'zingizning raqamingizni ulashingiz mumkin.")
        return
    name = await link_phone(m.from_user.id, m.contact.phone_number, m.from_user.full_name)
    await m.answer(f"✅ Akkaunt ulandi: <b>{html.escape(name)}</b>. Endi muddat va bron eslatmalari shu yerga keladi.",
                   reply_markup=main_kb())


@router.message(F.text == BTN_LAWYER)
async def lawyer_menu(m: Message):
    kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text=label, callback_data=f"law:{code}")]
                                               for code, label in AREAS])
    await m.answer("Qaysi soha bo'yicha advokat kerak?", reply_markup=kb)


@router.callback_query(F.data.startswith("law:"))
async def lawyer_list(c: CallbackQuery):
    area = c.data.split(":", 1)[1]
    rows = await lawyers(area if area != "general" else None)
    if not rows:
        await c.message.answer("Bu soha bo'yicha hozircha bo'sh advokat topilmadi. Saytda filtrlarni o'zgartirib ko'ring.")
    for p in rows:
        reasons = "\n".join(f"• {html.escape(r)}" for r in p.get("reasons", [])[:3])
        text = (f"<b>{html.escape(p['name'])}</b> ✔️ tasdiqlangan\n{html.escape(p.get('headline', ''))}\n"
                f"⭐ {p.get('rating', 0)} ({p.get('reviews_count', 0)} sharh) · {p.get('price_from', 0):,} so'mdan\n{reasons}").replace(",", " ")
        kb = InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="Profil va bron", url=web(f"/app/lawyers/{p['id']}"))]])
        await c.message.answer(text, reply_markup=kb)
    await c.answer()


@router.message(F.text == BTN_DEADLINES)
async def my_deadlines(m: Message):
    user = await get_user(m.from_user)
    rows = await deadlines(user)
    if not rows:
        await m.answer("Yaqin muddatlar yo'q. Saytdagi «Muddat kalkulyatori» orqali qo'shishingiz mumkin.")
        return
    lines = ["<b>Yaqin muddatlar:</b>"]
    for d in rows:
        left = (d["due_at"] - timezone.localdate()).days
        est = " (taxminiy)" if d["estimated"] else ""
        lines.append(f"• {d['due_at']:%d.%m.%Y} — {html.escape(d['title'])}{est} · {left} kun qoldi")
    await m.answer("\n".join(lines))


@router.callback_query(F.data.startswith("fb:"))
async def fb(c: CallbackQuery):
    _, kind, mid = c.data.split(":")
    user = await get_user(c.from_user)
    await feedback(user, int(mid), kind)
    await c.answer("Rahmat! Fikringiz sifat nazoratiga yuborildi." if kind == "error" else "Rahmat!")


@router.message(F.voice)
async def voice(m: Message, bot: Bot):
    file = await bot.get_file(m.voice.file_id)
    data = await bot.download_file(file.file_path)
    res = await transcribe(data.read())
    if not res.get("text"):
        await m.answer("Ovozni matnga aylantirib bo'lmadi (STT ulanmagan yoki ovoz tushunarsiz). Iltimos, yozib yuboring.")
        return
    await m.answer(f"🎙 Tushundim: «{html.escape(res['text'])}»")
    await handle_question(m, res["text"])


@router.message(F.text)
async def text(m: Message):
    await handle_question(m, m.text)


async def handle_question(m: Message, question: str):
    if len(question.strip()) < 3:
        await m.answer("Savolni to'liqroq yozing.")
        return
    user = await get_user(m.from_user)
    await m.bot.send_chat_action(m.chat.id, "typing")
    try:
        res = await answer(user, question)
    except Exception:
        log.exception("Bot javobida xato")
        await m.answer("Texnik xato yuz berdi. Birozdan keyin qayta urinib ko'ring.")
        return
    if res.get("limit"):
        await m.answer("Bepul tarifdagi kunlik savollar limiti tugadi. Pro tarif — cheksiz: " + web("/app/plans"))
        return
    if res.get("emergency"):
        await m.answer(render_emergency(res.get("emergency_screen") or await emergency(res.get("lang", "uz"))))
        return
    body, kb = render_answer(res)
    await m.answer(body[:4000], reply_markup=kb, disable_web_page_preview=True)
