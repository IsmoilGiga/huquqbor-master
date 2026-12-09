"""To'lov provayderlari (Payme, Click, Uzum — merchant hisobiga; sandbox), qaytarish va nizo oqimi (F-14.1, F-14.2)."""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.utils import timezone

from app.services.calendar import add_period
from app.services.infra import audit

from app.models.payments import Dispute, Payment, Plan, Refund, Subscription


def demo_checkout_enabled():
    return (settings.DEMO_MODE and (settings.DEBUG or settings.TESTING)
            and settings.OCTO_MODE == "off"
            and not (settings.PAYME_KEY or settings.CLICK_SECRET or settings.UZUM_SECRET))


def _merchant(booking) -> tuple[str, str, str]:
    f = booking.provider.formation
    merchant = (f.merchant if f else {}) or {}
    from app.services.octo import merchant_for
    if settings.OCTO_MODE in ("live", "test"):
        return "octo", merchant_for(booking), f.name if f else "Advokat"
    for provider in ("payme", "click", "uzum"):
        if merchant.get(provider) and _provider_enabled(provider):
            return provider, merchant[provider], f.name
    return "octo", merchant_for(booking), (f.name if f else "Advokat")


def _provider_enabled(provider: str) -> bool:
    return bool({"payme": settings.PAYME_KEY, "click": settings.CLICK_SECRET, "uzum": settings.UZUM_SECRET}.get(provider))


def checkout_url(p: Payment) -> str:
    if p.provider == "payme":
        params = base64.b64encode(f"m={p.merchant_id};ac.payment_id={p.id};a={p.amount * 100}".encode()).decode()
        return f"https://checkout.paycom.uz/{params}"
    if p.provider == "click":
        return (f"https://my.click.uz/services/pay?service_id={p.merchant_id}&merchant_id={p.merchant_id}"
                f"&amount={p.amount}&transaction_param={p.id}")
    if p.provider == "uzum":
        return f"https://www.apelsin.uz/open-service?serviceId={p.merchant_id}&order_id={p.id}&amount={p.amount * 100}"
    return f"/pay/{p.id}"


@transaction.atomic
def create_payment(*, booking=None, subscription=None, payer, amount: int | None = None) -> Payment:
    if booking is not None:
        provider, merchant, recipient = _merchant(booking)
        amount = booking.price
    else:
        from app.services.octo import merchant_for
        provider, merchant, recipient = ("octo", merchant_for(None), "HuquqBor")
    if provider == "octo" and demo_checkout_enabled():
        provider, merchant = "sandbox", "demo"
    p = Payment.objects.create(booking=booking, subscription=subscription, payer=payer, provider=provider,
                               merchant_id=merchant, recipient=recipient, amount=amount or 0, status="pending")
    if provider == "octo" and p.amount:
        from app.services.octo import ready
        from app.services.infra import Conflict
        if not ready(p):
            raise Conflict("Karta orqali to‘lov hozircha mavjud emas.")
    if booking and not p.amount:
        p.checkout_url = f"/app/bookings/{booking.pk}"
        mark_paid(p, "free")
    else:
        p.checkout_url = checkout_url(p)
    p.save(update_fields=["checkout_url"])
    audit("payment.create", p, f"To'lov: {p.amount} so'm → {recipient}", owner_id=payer.id)
    return p


def sandbox_signature(payment_id: int, status: str) -> str:
    return hmac.new(settings.SANDBOX_PAYMENT_SECRET.encode(), f"{payment_id}:{status}".encode(), hashlib.sha256).hexdigest()


@transaction.atomic
def mark_paid(p: Payment, external_id: str = "", raw: dict | None = None) -> Payment:
    if p.status == "paid":
        return p
    p.status, p.paid_at, p.external_id = "paid", timezone.now(), external_id or p.external_id
    p.raw = raw or p.raw
    p.save()
    if p.subscription_id:
        s = p.subscription
        s.status, s.started_at = "active", timezone.now()
        s.ends_at = s.started_at + timedelta(days=s.plan.period_days)
        s.save()
        if s.user_id:
            s.user.plan = s.plan.code
            s.user.save(update_fields=["plan"])
    audit("payment.paid", p, "To'lov tasdiqlandi", owner_id=p.payer_id)
    return p


def refund_booking(booking, *, percent: int, reason: str):
    p = booking.payments.filter(status__in=("paid", "pending")).order_by("-id").first()
    if p is None:
        return None
    amount = int(p.amount * percent / 100)
    if p.status == "pending":
        p.status = "cancelled"
        p.save(update_fields=["status"])
        return Refund.objects.create(payment=p, amount=0, reason=f"{reason} (to'lov bekor qilindi)")
    if p.provider == "octo":
        # The merchant processes the refund in OCTO. Never claim a refund before settlement.
        return Refund.objects.get_or_create(payment=p, status="pending",
            defaults={"amount": amount, "reason": reason})[0]
    r = Refund.objects.create(payment=p, amount=amount, reason=reason)
    p.status = "refunded" if percent >= 100 else "partially_refunded"
    p.save(update_fields=["status"])
    audit("payment.refund", r, f"Qaytarish {percent}%: {amount} so'm", owner_id=p.payer_id)
    return r


def open_dispute(booking, user, reason: str, description: str, evidence_ids) -> Dispute:
    from app.services.infra import Conflict
    if user.id != booking.client_id:
        raise Conflict("Nizoni faqat mijoz ochadi")
    if booking.status not in ("completed", "no_show", "accepted", "reminded", "finalized"):
        raise Conflict("Bu holatda nizo ochib bo'lmaydi")
    due = add_period(timezone.localdate(), settings.DISPUTE_SLA_DAYS, "working_day")
    d = Dispute.objects.create(booking=booking, opened_by=user, reason=reason if reason in dict(Dispute.REASONS) else "other",
                               description=description[:4000], evidence_document_ids=list(evidence_ids or []), due_at=due)
    booking.status = "dispute"
    booking.save(update_fields=["status"])
    if evidence_ids:
        from app.models.accounts import ConsentGrant
        from django.contrib.auth import get_user_model
        for mod in get_user_model().objects.filter(role="moderator", is_active=True)[:5]:
            ConsentGrant.objects.create(owner=user, grantee=mod, purpose="dispute", booking_id=booking.id,
                                        file_ids=list(evidence_ids), expires_at=timezone.now() + timedelta(days=14))
    from app.services.dispatch import notify
    notify(booking.provider.user, "booking", "Mijoz nizo ochdi",
           f"Sabab: {d.get_reason_display()}. Javobingizni {due:%d.%m} gacha yozing.", related=("Dispute", d.id))
    audit("dispute.open", d, f"Nizo: {d.get_reason_display()}", owner_id=booking.client_id)
    return d


@transaction.atomic
def decide_dispute(d: Dispute, moderator, decision: str, text: str, percent: int | None = None) -> Dispute:
    if d.status == "decided":
        return d
    d.decision, d.decision_text, d.decided_by, d.decided_at, d.status = decision, text[:4000], moderator, timezone.now(), "decided"
    d.save()
    if decision == "refund_full":
        refund_booking(d.booking, percent=100, reason="Nizo qarori")
    elif decision == "refund_partial":
        refund_booking(d.booking, percent=percent or 50, reason="Nizo qarori (qisman)")
    d.booking.status = "finalized"
    d.booking.save(update_fields=["status"])
    from app.services.dispatch import notify
    for u in (d.booking.client, d.booking.provider.user):
        notify(u, "booking", "Nizo bo'yicha qaror", f"{d.get_decision_display()}. {text[:200]}", related=("Dispute", d.id))
    audit("dispute.decide", d, f"Qaror: {decision}", owner_id=d.booking.client_id)
    return d


@transaction.atomic
def subscribe(user, plan: Plan, org=None) -> tuple[Subscription, Payment | None]:
    sub = Subscription.objects.create(user=None if org else user, org=org, plan=plan, seats=plan.seats)
    if not plan.price:
        sub.status, sub.started_at = "active", timezone.now()
        sub.ends_at = sub.started_at + timedelta(days=plan.period_days)
        sub.save()
        if not org:
            user.plan = plan.code
            user.save(update_fields=["plan"])
        return sub, None
    return sub, create_payment(subscription=sub, payer=user, amount=plan.price)


# ------------------------------------------------------------------ provayder webhooklari (tuzilma)
def verify_payme(auth_header: str) -> bool:
    if not settings.PAYME_KEY:
        return False
    try:
        decoded = base64.b64decode(auth_header.split(" ", 1)[1]).decode()
    except Exception:
        return False
    return hmac.compare_digest(decoded, f"Paycom:{settings.PAYME_KEY}")


def verify_click(data: dict) -> bool:
    if not settings.CLICK_SECRET:
        return False
    sign = hashlib.md5(f"{data.get('click_trans_id')}{data.get('service_id')}{settings.CLICK_SECRET}"
                       f"{data.get('merchant_trans_id')}{data.get('merchant_prepare_id', '')}{data.get('amount')}"
                       f"{data.get('action')}{data.get('sign_time')}".encode()).hexdigest()
    return hmac.compare_digest(sign, str(data.get("sign_string", "")))


def verify_uzum(body: bytes, signature: str) -> bool:
    if not settings.UZUM_SECRET:
        return False
    good = hmac.new(settings.UZUM_SECRET.encode(), body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(good, signature or "")


def payme_rpc(payload: dict) -> dict:
    """Payme Merchant API (JSON-RPC): CheckPerformTransaction, CreateTransaction, PerformTransaction, CancelTransaction,
    CheckTransaction. Summa tiyinda."""
    method, params, rid = payload.get("method"), payload.get("params", {}), payload.get("id")
    pid = (params.get("account") or {}).get("payment_id")
    qs = Payment.objects.filter(provider="payme")
    p = qs.filter(pk=pid).first() if pid else qs.filter(external_id=params.get("id")).exclude(external_id="").first()
    if p is None:
        return {"id": rid, "error": {"code": -31050, "message": "To'lov topilmadi"}}
    if method == "CheckPerformTransaction":
        ok = int(params.get("amount", 0)) == p.amount * 100 and p.status == "pending"
        return {"id": rid, "result": {"allow": True}} if ok else {"id": rid, "error": {"code": -31001, "message": "Summa"}}
    if method == "CreateTransaction":
        p.external_id = params.get("id", "")
        p.save(update_fields=["external_id"])
        return {"id": rid, "result": {"create_time": int(timezone.now().timestamp() * 1000), "transaction": str(p.id), "state": 1}}
    if method == "PerformTransaction":
        mark_paid(p, params.get("id", ""), payload)
        return {"id": rid, "result": {"transaction": str(p.id), "perform_time": int(timezone.now().timestamp() * 1000), "state": 2}}
    if method == "CancelTransaction":
        p.status = "cancelled"
        p.save(update_fields=["status"])
        return {"id": rid, "result": {"transaction": str(p.id), "cancel_time": int(timezone.now().timestamp() * 1000), "state": -1}}
    if method == "CheckTransaction":
        state = 2 if p.status == "paid" else -1 if p.status == "cancelled" else 1
        return {"id": rid, "result": {"transaction": str(p.id), "state": state}}
    return {"id": rid, "error": {"code": -32601, "message": "Metod topilmadi"}}


def dumps(d) -> str:
    return json.dumps(d, ensure_ascii=False)
