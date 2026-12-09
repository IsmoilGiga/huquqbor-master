"""Marketplace biznes mantiqi: tushuntiriladigan saralash (AI-12), narx yo'riqchisi (AI-13), konflikt (AI-14),
bron holatlari va xizmat qoidalari SR-01…SR-10, eslatmalar, avtomatik bekor qilish (AC-21)."""
from __future__ import annotations

import statistics
from datetime import timedelta

from django.conf import settings
from django.db import IntegrityError, transaction
from django.db.models import Q
from django.utils import timezone

from app.services.infra import Conflict, Gone, audit
from app.services.security import encrypt_text, party_hash, party_shingles, shingle_similarity
from app.models.legal import AREA_LABELS

from app.models.marketplace import ACTIVE_BOOKING, Booking, ClientMatter, ConflictCheck, Consultation, Promotion, ProviderProfile, ServicePackage, Slot

LANG_LABELS = {"uz": "o'zbek", "ru": "rus", "en": "ingliz"}


# ------------------------------------------------------------------ AI-14 konflikt
def conflict_for(provider: ProviderProfile, counterparty: str, *, client=None, booking=None, context="search") -> str:
    """1) yangi mijozning qarshi tarafi — advokatning faol mijozi bo'lsa: konflikt (aniq xesh) yoki ehtimol (noaniq);
    2) yangi mijozning o'zi advokat ishidagi qarshi taraf bo'lsa: konflikt."""
    counterparty = (counterparty or "").strip()
    client_name = (getattr(client, "full_name", "") or "").strip()
    if not counterparty and not client_name:
        return "clear"
    h = party_hash(counterparty) if counterparty else ""
    sh = party_shingles(counterparty) if counterparty else []
    client_h = party_hash(client_name) if client_name else ""
    result, matched, best = "clear", [], 0.0
    for m in ClientMatter.objects.filter(provider=provider, status="active"):
        if h and m.client_hash and m.client_hash == h:
            result, best = "conflict", 1.0
            matched.append(m.id)
        elif h and m.client_shingles and result != "conflict":
            sim = shingle_similarity(sh, m.client_shingles)
            if sim >= 0.72:
                result, best = "potential", max(best, sim)
                matched.append(m.id)
        if client_h and m.opposing_hash and m.opposing_hash == client_h:
            result, best = "conflict", 1.0
            matched.append(m.id)
    ConflictCheck.objects.create(provider=provider, client=client if getattr(client, "pk", None) else None,
                                 booking=booking, context=context, party_hash=h or client_h, result=result,
                                 matched_matter_ids=sorted(set(matched)), similarity=round(best, 3))
    return result


def register_matter(booking: Booking):
    """Qabul qilingan bron advokat CRM iga yoziladi — keyingi konflikt tekshiruvlari uchun."""
    client_name = booking.client.full_name or booking.client.phone
    cp = booking.counterparty
    ClientMatter.objects.get_or_create(
        provider=booking.provider, client_user=booking.client, title=f"{booking.package.title} — {client_name}",
        defaults={"client_label": client_name, "client_hash": party_hash(client_name),
                  "client_shingles": party_shingles(client_name), "opposing_hash": party_hash(cp) if cp else "",
                  "opposing_shingles": party_shingles(cp) if cp else []})


# ------------------------------------------------------------------ AI-12 saralash
def rank_providers(*, area=None, lang=None, region=None, price_max=None, available=None, urgent=False, q=None,
                   counterparty=None, client=None, limit=30) -> dict:
    """AC-16: tasdiqlanmagan profil ko'rinmaydi; AC-18: konflikt bo'lsa ko'rinmaydi (sabab ochilmaydi);
    AC-34: 'Reklama' alohida, organik tartib o'zgarmaydi."""
    now = timezone.now()
    qs = ProviderProfile.objects.filter(status="verified").select_related("user", "formation").prefetch_related("packages")
    if q:
        qs = qs.filter(Q(user__full_name__icontains=q) | Q(headline__icontains=q) | Q(bio__icontains=q))
    window_end = now + timedelta(hours=48)
    rows, hidden = [], 0
    for p in qs:
        if area and area not in (p.areas or []):
            continue
        if lang and lang not in (p.langs or []):
            continue
        if region and region not in (p.regions or []) and "online" not in (p.regions or []):
            continue
        packages = [pk for pk in p.packages.all() if pk.active]
        if not packages:
            continue
        min_price = min(pk.price for pk in packages)
        if price_max and min_price > int(price_max):
            continue
        if urgent and not (p.accepts_urgent or any(pk.is_urgent for pk in packages)):
            continue
        next_slot = Slot.objects.filter(provider=p, status="free", start__gt=now + timedelta(minutes=30)).order_by("start").first()
        if available and (next_slot is None or next_slot.start > window_end):
            continue
        if counterparty and conflict_for(p, counterparty, client=client, context="search") != "clear":
            hidden += 1
            continue
        reasons, score = [], 0.0
        if area and area in p.areas:
            score += 30
            reasons.append(f"{AREA_LABELS.get(area, area)} bo'yicha ixtisoslashgan")
        if lang and lang in p.langs:
            score += 8
            reasons.append(f"{LANG_LABELS.get(lang, lang)} tilida maslahat beradi")
        if next_slot and next_slot.start <= window_end:
            score += 15
            reasons.append(f"Eng yaqin bo'sh vaqt: {timezone.localtime(next_slot.start):%d.%m %H:%M}")
        bayes = (p.rating * p.reviews_count + 4.2 * 5) / (p.reviews_count + 5) if p.reviews_count else 4.2
        score += (bayes - 3) * 10
        if p.reviews_count:
            reasons.append(f"Reyting {p.rating:.1f} ({p.reviews_count} ta tasdiqlangan sharh)")
        if p.response_minutes <= 30:
            score += 8
            reasons.append(f"Odatda {p.response_minutes} daqiqada javob beradi")
        score += min(p.experience_years, 20) * 0.6
        if p.experience_years:
            reasons.append(f"{p.experience_years} yillik tajriba")
        if price_max:
            score += 5
            reasons.append("Narx byudjetingizga mos")
        score -= p.lawyer_cancellations * 3
        rows.append({"provider": p, "score": round(score, 2), "reasons": reasons[:4], "min_price": min_price,
                     "next_slot": next_slot.start if next_slot else None})
    rows.sort(key=lambda r: r["score"], reverse=True)
    promoted_ids = set(Promotion.objects.filter(active=True, ethics_checked=True, starts_at__lte=now, ends_at__gte=now,
                                                **({"area": area} if area else {})).values_list("provider_id", flat=True))
    ads = [r for r in rows if r["provider"].id in promoted_ids][:2]
    return {"results": rows[:limit], "ads": ads, "hidden_by_conflict": hidden,
            "ranking_criteria": ["ixtisoslik", "til", "48 soat ichida bo'sh vaqt", "tasdiqlangan sharhlar",
                                 "javob tezligi", "tajriba", "narx"]}


def price_guide(area: str | None) -> dict:
    """AI-13: paketlar bo'yicha diapazon; narxni advokat belgilaydi."""
    qs = ServicePackage.objects.filter(active=True, provider__status="verified").select_related("provider")
    prices = [p.price for p in qs if not area or area in (p.provider.areas or [])]
    if not prices:
        return {"area": area, "count": 0}
    prices.sort()
    q1 = prices[len(prices) // 4]
    q3 = prices[(3 * len(prices)) // 4]
    return {"area": area, "count": len(prices), "min": prices[0], "median": int(statistics.median(prices)),
            "typical_from": q1, "typical_to": q3, "max": prices[-1],
            "note": "Bu faqat diapazon. Aniq narxni advokat paketda oldindan belgilaydi (SR-06)."}


# ------------------------------------------------------------------ bron
def cancellation_policy() -> dict:
    return {"free_until_hours": settings.FREE_CANCEL_HOURS, "late_refund_percent": settings.LATE_CANCEL_REFUND_PERCENT,
            "lawyer_cancel": "to'liq qaytarish", "no_response_hours": settings.LAWYER_RESPONSE_HOURS,
            "text": (f"Konsultatsiyadan {settings.FREE_CANCEL_HOURS} soat oldin bekor qilsangiz — to'liq qaytariladi; "
                     f"keyin — {settings.LATE_CANCEL_REFUND_PERCENT}%. Advokat bekor qilsa yoki "
                     f"{settings.LAWYER_RESPONSE_HOURS} soat ichida javob bermasa — to'liq qaytariladi.")}


def alternatives(booking_or_area, *, exclude_provider=None, n=3) -> list[dict]:
    area = booking_or_area.area if isinstance(booking_or_area, Booking) else booking_or_area
    res = rank_providers(area=area if area != "general" else None, available=True)["results"]
    out = []
    for r in res:
        if exclude_provider and r["provider"].id == exclude_provider:
            continue
        out.append({"id": r["provider"].id, "name": r["provider"].user.display_name, "min_price": r["min_price"],
                    "next_slot": r["next_slot"], "reasons": r["reasons"][:2]})
        if len(out) >= n:
            break
    return out


def nearby_slots(slot: Slot, n=3) -> list[dict]:
    rows = Slot.objects.filter(provider=slot.provider, status="free", start__gt=timezone.now()).exclude(pk=slot.pk) \
        .order_by("start")[:n]
    return [{"id": s.id, "start": s.start, "end": s.end, "mode": s.mode} for s in rows]


def expire_holds() -> int:
    """SR-01: slot 10 daqiqa ushlanadi, keyin avtomatik bo'shaydi."""
    now = timezone.now()
    n = 0
    for b in Booking.objects.filter(status="held", hold_expires_at__lt=now).select_related("slot"):
        with transaction.atomic():
            b.status, b.cancelled_at, b.cancelled_by, b.cancel_reason = "cancelled", now, "system", "Ushlash muddati tugadi"
            b.save(update_fields=["status", "cancelled_at", "cancelled_by", "cancel_reason"])
            Slot.objects.filter(pk=b.slot_id, status="held").update(status="free")
            n += 1
    return n


def create_hold(*, client, slot_id: int, package_id: int, counterparty: str = "", area: str = "general",
                conversation=None, mode: str | None = None) -> Booking:
    expire_holds()
    slot = Slot.objects.select_related("provider").filter(pk=slot_id).first()
    package = ServicePackage.objects.filter(pk=package_id, active=True).first()
    if slot is None or package is None or package.provider_id != slot.provider_id:
        raise Conflict("Slot yoki paket topilmadi")
    provider = slot.provider
    if not provider.is_bookable:
        raise Conflict("Bu advokat hozir bron qabul qilmaydi", alternatives=alternatives(area))
    if slot.start <= timezone.now():
        raise Conflict("Bu vaqt o'tib ketgan", nearby=nearby_slots(slot))
    from app.models.navigator import Conversation
    if conversation and Conversation.objects.filter(pk=getattr(conversation, "pk", conversation), user=client,
                                                    urgency="U3").exists():
        raise Conflict("Shoshilinch holat: avval shoshilinch ekranni oching (SR-04)", code="emergency")
    if Booking.objects.filter(client=client, status__in=ACTIVE_BOOKING, slot__start__lt=slot.end,
                              slot__end__gt=slot.start).exists():
        raise Conflict("Sizda shu vaqtga boshqa faol bron bor (SR-02)")
    result = conflict_for(provider, counterparty, client=client, context="booking")
    if result == "conflict":
        raise Conflict("Bu advokat hozir mavjud emas", alternatives=alternatives(area, exclude_provider=provider.id))
    try:
        with transaction.atomic():
            updated = Slot.objects.filter(pk=slot.pk, status="free").update(status="held")
            if not updated:
                raise IntegrityError("slot band")
            booking = Booking.objects.create(
                client=client, provider=provider, slot=slot, package=package, status="held", area=area or "general",
                mode=mode or slot.mode, conversation_id=getattr(conversation, "pk", conversation), price=package.price,
                cancellation_policy=cancellation_policy(), counterparty_enc=encrypt_text(counterparty or ""),
                counterparty_hash=party_hash(counterparty) if counterparty else "", conflict_status="potential"
                if result == "potential" else "clear", hold_expires_at=timezone.now() + timedelta(minutes=settings.HOLD_MINUTES))
            last = ConflictCheck.objects.filter(provider=provider, client=client, context="booking",
                                                booking__isnull=True).order_by("-id").first()
            if last:
                last.booking = booking
                last.save(update_fields=["booking"])
    except IntegrityError:
        raise Conflict("Bu vaqtni boshqa mijoz band qildi", nearby=nearby_slots(slot)) from None
    audit("booking.hold", booking, f"Slot ushlandi: {provider}", {"slot": slot.id, "package": package.id})
    return booking


def confirm(booking: Booking, client) -> dict:
    """AC-19: narx, paket va bekor qilish qoidasi tasdiq ekranida; to'lov faqat 'Tasdiqlash' dan keyin yaratiladi."""
    if booking.client_id != client.id:
        raise Conflict("Bu bron sizniki emas")
    if booking.status != "held":
        raise Conflict(f"Bron holati: {booking.get_status_display()}")
    if booking.hold_expires_at and booking.hold_expires_at < timezone.now():
        expire_holds()
        raise Gone("Ushlash muddati (10 daqiqa) tugadi. Vaqtni qayta tanlang")
    from app.services.payments import create_payment
    with transaction.atomic():
        booking = Booking.objects.select_for_update().get(pk=booking.pk)
        if booking.status != "held":
            raise Conflict(f"Bron holati: {booking.get_status_display()}")
        booking.status = "confirmed"
        booking.confirmed_at = timezone.now()
        booking.lawyer_deadline_at = booking.confirmed_at + timedelta(hours=settings.LAWYER_RESPONSE_HOURS)
        booking.save(update_fields=["status", "confirmed_at", "lawyer_deadline_at"])
        Slot.objects.filter(pk=booking.slot_id).update(status="booked")
        payment = create_payment(booking=booking, payer=client)
    from app.services.dispatch import notify
    notify(booking.provider.user, "booking", "Yangi konsultatsiya so'rovi",
           f"{timezone.localtime(booking.slot.start):%d.%m %H:%M}, {booking.package.title}. "
           f"{settings.LAWYER_RESPONSE_HOURS} soat ichida qabul qiling yoki rad eting.", related=("Booking", booking.id))
    audit("booking.confirm", booking, "Mijoz bronni tasdiqladi", {"payment": payment.id})
    return {"payment_id": payment.id, "checkout_url": payment.checkout_url, "amount": payment.amount}


def accept(booking: Booking, lawyer_user, *, no_conflict: bool) -> Booking:
    if booking.provider.user_id != lawyer_user.id:
        raise Conflict("Bu so'rov sizga tegishli emas")
    if booking.status != "confirmed":
        raise Conflict(f"Bron holati: {booking.get_status_display()}")
    if booking.price and booking.payments.filter(provider__in=("octo", "sandbox")).exists() and not booking.payments.filter(status="paid").exists():
        raise Conflict("Avval mijoz to‘lovni yakunlashi kerak.")
    if booking.conflict_status == "potential" and not no_conflict:
        raise Conflict("Konflikt ehtimoli bor: qabul qilishdan oldin konflikt yo'qligini tasdiqlang (BR-15)",
                       code="conflict_declaration_required")
    now = timezone.now()
    booking.status, booking.accepted_at = "accepted", now
    if booking.conflict_status == "potential":
        booking.lawyer_conflict_declared_at = now
        ConflictCheck.objects.filter(booking=booking).update(lawyer_decision="no_conflict", lawyer_declared_at=now)
    booking.meeting_url = f"{settings.VIDEO_BASE_URL}{booking.id}-{booking.slot.start:%m%d%H%M}" \
        if booking.mode in ("video", "phone") else ""
    booking.save()
    Consultation.objects.get_or_create(booking=booking)
    register_matter(booking)
    if booking.package.requires_agreement:
        from app.models.marketplace import EngagementAgreement
        EngagementAgreement.objects.get_or_create(booking=booking, defaults={"text": agreement_text(booking)})
    mins = int((now - (booking.confirmed_at or now)).total_seconds() // 60)
    prof = booking.provider
    prof.response_minutes = int((prof.response_minutes * 4 + mins) / 5) if prof.response_minutes else mins
    prof.save(update_fields=["response_minutes"])
    from app.services.dispatch import notify
    notify(booking.client, "booking", "Advokat konsultatsiyani qabul qildi",
           f"{prof} · {timezone.localtime(booking.slot.start):%d.%m %H:%M}. Eslatma 24 va 1 soat oldin keladi.",
           related=("Booking", booking.id))
    audit("booking.accept", booking, "Advokat qabul qildi", {"conflict_declared": bool(booking.lawyer_conflict_declared_at)},
          owner_id=booking.client_id)
    return booking


def _refund_all(booking: Booking, percent: int, reason: str):
    from app.services.payments import refund_booking
    return refund_booking(booking, percent=percent, reason=reason)


def cancel(booking: Booking, user, reason: str = "") -> dict:
    if booking.status not in ACTIVE_BOOKING:
        raise Conflict(f"Bron holati: {booking.get_status_display()}")
    now = timezone.now()
    if user.id == booking.client_id:
        by = "client"
        hours_left = (booking.slot.start - now).total_seconds() / 3600
        percent = 100 if hours_left >= settings.FREE_CANCEL_HOURS or booking.status in ("held",) else \
            settings.LATE_CANCEL_REFUND_PERCENT
    elif user.id == booking.provider.user_id or user.role in ("moderator", "admin"):
        by = "lawyer" if user.id == booking.provider.user_id else user.role
        percent = 100
        if by == "lawyer":
            ProviderProfile.objects.filter(pk=booking.provider_id).update(
                lawyer_cancellations=booking.provider.lawyer_cancellations + 1)
    else:
        raise Conflict("Bu bronni bekor qila olmaysiz")
    with transaction.atomic():
        booking.status, booking.cancelled_at, booking.cancelled_by = "cancelled", now, by
        booking.cancel_reason = reason[:255]
        booking.save(update_fields=["status", "cancelled_at", "cancelled_by", "cancel_reason"])
        Slot.objects.filter(pk=booking.slot_id).update(status="free")
        refund = _refund_all(booking, percent, f"Bekor qilindi ({by})")
    from app.services.dispatch import notify
    other = booking.provider.user if by == "client" else booking.client
    notify(other, "booking", "Konsultatsiya bekor qilindi", f"{timezone.localtime(booking.slot.start):%d.%m %H:%M} "
           f"dagi konsultatsiya bekor qilindi. {reason}", related=("Booking", booking.id))
    audit("booking.cancel", booking, f"Bekor qilindi: {by}", {"refund_percent": percent}, owner_id=booking.client_id)
    return {"refund_percent": percent, "refund_id": getattr(refund, "id", None),
            "alternatives": alternatives(booking, exclude_provider=booking.provider_id) if by != "client" else []}


def reschedule(booking: Booking, user, new_slot_id: int) -> Booking:
    if user.id not in (booking.client_id, booking.provider.user_id):
        raise Conflict("Ruxsat yo'q")
    if booking.status not in ACTIVE_BOOKING:
        raise Conflict("Faol bron emas")
    with transaction.atomic():
        new = Slot.objects.select_for_update().filter(pk=new_slot_id, provider=booking.provider, status="free",
                                                      start__gt=timezone.now()).first()
        if new is None:
            raise Conflict("Yangi vaqt bo'sh emas", nearby=nearby_slots(booking.slot))
        old_id = booking.slot_id
        Slot.objects.filter(pk=new.pk).update(status="booked" if booking.status != "held" else "held")
        booking.slot = new
        booking.reminded_24_at = booking.reminded_1_at = None
        if booking.status == "reminded":
            booking.status = "accepted"
        booking.save()
        Slot.objects.filter(pk=old_id).update(status="free")
    audit("booking.reschedule", booking, "Vaqt o'zgartirildi", {"slot": new.id}, owner_id=booking.client_id)
    return booking


def auto_cancel_unanswered() -> int:
    """AC-21: advokat 2 soat ichida javob bermasa — 'Bekor (advokat javob bermadi)', to'lov qaytadi, 3 muqobil."""
    from app.services.dispatch import notify
    n = 0
    for b in Booking.objects.filter(status="confirmed", lawyer_deadline_at__lt=timezone.now()).select_related("provider__user", "slot"):
        with transaction.atomic():
            b.status, b.cancelled_at, b.cancelled_by = "cancelled", timezone.now(), "system"
            b.cancel_reason = "Advokat javob bermadi"
            b.save(update_fields=["status", "cancelled_at", "cancelled_by", "cancel_reason"])
            Slot.objects.filter(pk=b.slot_id).update(status="free")
            _refund_all(b, 100, "Advokat javob bermadi")
        alts = alternatives(b, exclude_provider=b.provider_id)
        names = ", ".join(a["name"] for a in alts) or "katalogdan boshqa advokat tanlang"
        notify(b.client, "booking", "Bron bekor qilindi: advokat javob bermadi",
               f"To'lov to'liq qaytariladi. Muqobil advokatlar: {names}.", related=("Booking", b.id),
               data={"alternatives": alts})
        audit("booking.auto_cancel", b, "Bekor (advokat javob bermadi)", {"alternatives": [a["id"] for a in alts]},
              owner_id=b.client_id)
        n += 1
    return n


def send_reminders() -> int:
    """24 va 1 soat oldin eslatma (oqim D)."""
    from app.services.dispatch import notify
    now = timezone.now()
    n = 0
    for b in Booking.objects.filter(status__in=("accepted", "reminded"), slot__start__gt=now).select_related("slot", "provider__user", "client"):
        delta = b.slot.start - now
        when = timezone.localtime(b.slot.start)
        if delta <= timedelta(hours=24) and not b.reminded_24_at:
            for u in (b.client, b.provider.user):
                notify(u, "booking", "Ertaga konsultatsiya", f"{when:%d.%m %H:%M} · {b.package.title}",
                       related=("Booking", b.id), critical=True)
            b.reminded_24_at, b.status = now, "reminded"
            b.save(update_fields=["reminded_24_at", "status"])
            n += 1
        if delta <= timedelta(hours=1) and not b.reminded_1_at:
            for u in (b.client, b.provider.user):
                notify(u, "booking", "1 soatdan keyin konsultatsiya", f"{when:%H:%M}. Havola: {b.meeting_url or 'chat'}",
                       related=("Booking", b.id), critical=True)
            b.reminded_1_at, b.status = now, "reminded"
            b.save(update_fields=["reminded_1_at", "status"])
            n += 1
    return n


def agreement_text(booking: Booking) -> str:
    p = booking.provider
    return (f"YURIDIK YORDAM KO'RSATISH TO'G'RISIDA SHARTNOMA (namuna)\n\n"
            f"Advokat: {p.user.display_name}, litsenziya № {p.license_no or '—'}, {p.formation or 'advokatlik tuzilmasi'}.\n"
            f"Mijoz: {booking.client.display_name}.\n"
            f"Xizmat: {booking.package.title}. {booking.package.scope}\n"
            f"Haq: {booking.price:,} so'm".replace(",", " ") + " — advokatlik tuzilmasining hisob raqamiga to'lanadi.\n"
            "Advokatlik siri qonun bilan himoyalanadi. Shartnoma OneID yoki E-IMZO orqali qabul qilinadi.\n"
            "Shartnoma matni namuna bo'lib, Legal QA va advokat tomonidan tasdiqlanadi.")
