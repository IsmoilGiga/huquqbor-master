"""Hosted OCTO checkout. No card credentials or bank OTPs pass through Django."""
import hashlib
import hmac
from decimal import Decimal, InvalidOperation
from urllib.parse import urlsplit
from uuid import UUID, uuid4

import httpx
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from app.models.payments import Payment, Refund
from app.services.payments import mark_paid


class CheckoutError(Exception):
    pass


def merchant_for(booking):
    if booking is None:
        return settings.OCTO_SHOP_ID if settings.OCTO_MODE == "test" else settings.OCTO_PLATFORM_SHOP_ID
    firm = booking.provider.formation
    if not firm:
        return ""
    mid = (firm.merchant or {}).get("octo")
    if mid:
        return str(mid)
    if settings.OCTO_MODE == "test" or settings.OCTO_FORMATION_ID == str(firm.pk):
        return settings.OCTO_SHOP_ID
    return ""


def ready(p):
    if p.provider != "octo" or p.currency != "UZS" or p.amount <= 0 or not (p.booking_id or p.subscription_id):
        return False
    if settings.OCTO_MODE not in ("test", "live") or not settings.OCTO_SECRET:
        return False
    if not settings.OCTO_SHOP_ID.isascii() or not settings.OCTO_SHOP_ID.isdigit():
        return False
    if settings.OCTO_MODE == "live" and (settings.DEMO_MODE or settings.DEBUG or p.payer.is_demo):
        return False
    if p.booking_id and settings.OCTO_MODE == "live" and (p.booking.provider.is_demo or
            not p.booking.provider.formation or p.booking.provider.formation.is_demo):
        return False
    site = urlsplit(settings.OCTO_SITE_URL)
    return bool(site.scheme == "https" and site.hostname and not site.username and not site.query and
                not site.fragment and not site.path and merchant_for(p.booking) == settings.OCTO_SHOP_ID and
                p.merchant_id in ("", settings.OCTO_SHOP_ID) and
                (not p.raw.get("mode") or p.raw["mode"] == settings.OCTO_MODE))


def request_octo(order, **values):
    try:
        reply = httpx.post("https://secure.octo.uz/prepare_payment", json={
            "octo_shop_id": int(settings.OCTO_SHOP_ID), "octo_secret": settings.OCTO_SECRET,
            "shop_transaction_id": order, **values,
        }, timeout=10, follow_redirects=False)
        reply.raise_for_status()
        body = reply.json()
        if body["error"] != 0 or body["data"]["shop_transaction_id"] != order:
            raise CheckoutError
        return body["data"]
    except (httpx.HTTPError, KeyError, ValueError, TypeError) as exc:
        raise CheckoutError from exc


def check_amount(data, p, required=False):
    try:
        if (required or "total_sum" in data) and Decimal(str(data.get("total_sum"))) != p.amount:
            raise CheckoutError
    except InvalidOperation as exc:
        raise CheckoutError from exc
    if data.get("currency", "UZS") != "UZS":
        raise CheckoutError


def start(pk, user, language):
    # Persist the idempotency key before contacting OCTO, including on network timeouts.
    with transaction.atomic():
        p = Payment.objects.select_for_update().get(pk=pk, payer=user, provider="octo")
        if not ready(p) or p.status != "pending" or p.raw.get("test_done"):
            raise CheckoutError
        if p.booking_id and (p.booking.status not in ("confirmed", "accepted", "reminded") or
                p.booking.price != p.amount or p.booking.slot.start <= timezone.now()):
            raise CheckoutError
        if p.subscription_id and p.subscription.status != "pending":
            raise CheckoutError
        if not p.raw.get("order"):
            p.merchant_id = settings.OCTO_SHOP_ID
            p.raw = {"order": str(uuid4()), "mode": settings.OCTO_MODE}
            p.save(update_fields=["merchant_id", "raw"])
        if p.external_id:
            return p.raw["redirect"]
    site = settings.OCTO_SITE_URL
    data = request_octo(p.raw["order"], auto_capture=True, test=settings.OCTO_MODE == "test",
        init_time=timezone.localtime(p.created_at).strftime("%Y-%m-%d %H:%M:%S"),
        total_sum=p.amount, currency="UZS", description=f"HuquqBor {p.pk}",
        payment_methods=[{"method": m} for m in ("bank_card", "uzcard", "humo")],
        return_url=f"{site}/pay/{p.pk}?return=1", notify_url=f"{site}/api/v1/payments/webhook/octo/",
        language=language, ttl=15)
    check_amount(data, p, required=True)
    try:
        uid = str(UUID(data["octo_payment_UUID"]))
        target = data["octo_pay_url"]
        url = urlsplit(target)
    except (KeyError, ValueError, TypeError, AttributeError) as exc:
        raise CheckoutError from exc
    if url.scheme != "https" or url.netloc not in {"pay2.octo.uz", "pay.octo.uz"} or url.path != f"/pay/{uid}":
        raise CheckoutError
    with transaction.atomic():
        current = Payment.objects.select_for_update().get(pk=p.pk)
        if current.status != "pending" or current.raw.get("order") != p.raw["order"] or current.external_id not in ("", uid):
            raise CheckoutError
        current.external_id = uid
        current.raw["redirect"] = target
        current.save(update_fields=["external_id", "raw"])
    return target


def reconcile(p):
    # A browser return or notification only triggers this authenticated server-to-server lookup.
    if not ready(p) or not p.external_id or not p.raw.get("order"):
        raise CheckoutError
    info = request_octo(p.raw["order"])
    check_amount(info, p)
    if info.get("octo_payment_UUID") != p.external_id:
        raise CheckoutError
    with transaction.atomic():
        current = Payment.objects.select_for_update().get(pk=p.pk)
        if current.external_id != p.external_id or current.amount != p.amount or current.raw.get("order") != p.raw["order"]:
            raise CheckoutError
        if current.status not in ("pending", "cancelled") or current.raw.get("test_done"):
            return current
        if info.get("status") == "succeeded":
            if current.raw["mode"] == "test":
                current.raw["test_done"] = True
                current.status = "cancelled"
                current.save(update_fields=["raw", "status"])
            elif current.status == "cancelled" or (current.booking_id and current.booking.status == "cancelled"):
                Refund.objects.get_or_create(payment=current, status="pending",
                    defaults={"amount": current.amount, "reason": "OCTO: late payment after cancellation"})
            else:
                mark_paid(current, current.external_id)
        elif info.get("status") in ("canceled", "cancelled", "failed", "expired") and current.status == "pending":
            current.status = "failed"
            current.save(update_fields=["status"])
        return current


def notify(data):
    uid, order = data.get("octo_payment_UUID"), data.get("shop_transaction_id")
    if not isinstance(uid, str) or not uid or not isinstance(order, str) or not order:
        raise CheckoutError
    p = Payment.objects.filter(provider="octo", external_id=uid, raw__order=order).first()
    if not p:
        raise CheckoutError
    if settings.OCTO_NOTIFY_KEY:
        expected = hashlib.sha1((settings.OCTO_NOTIFY_KEY + uid + str(data.get("status", ""))).encode()).hexdigest()
        if not hmac.compare_digest(expected.encode(), str(data.get("signature", "")).lower().encode()):
            raise CheckoutError
    check_amount(data, p)
    reconcile(p)

