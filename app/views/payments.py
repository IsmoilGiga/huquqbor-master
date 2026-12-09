"""E-14 API: to'lov (Idempotency-Key), webhooklar, qaytarish, nizo, tariflar va obuna."""
from __future__ import annotations

import secrets
import time
from django.db import transaction
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from app.services.infra import audit, idempotent

from app.services import payments as services, octo
from django.conf import settings
from app.models.payments import Dispute, Payment, Plan, Subscription


def payment_dict(p: Payment) -> dict:
    return {"id": p.id, "provider": p.provider,
            "available": octo.ready(p) if p.provider == "octo" else (p.provider == "sandbox" and services.demo_checkout_enabled()),
            "started": bool(p.external_id), "test": p.provider == "sandbox" or p.raw.get("mode", settings.OCTO_MODE) == "test",
            "test_done": bool(p.raw.get("test_done")), "provider_label": p.get_provider_display(), "amount": p.amount,
            "currency": p.currency, "status": p.status, "status_label": p.get_status_display(),
            "recipient": p.recipient, "merchant_id": p.merchant_id, "checkout_url": p.checkout_url,
            "booking": p.booking_id, "subscription": p.subscription_id, "created_at": p.created_at, "paid_at": p.paid_at,
            "refunds": [{"amount": r.amount, "status": r.status, "reason": r.reason, "created_at": r.created_at} for r in p.refunds.all()]}


class PaymentsView(APIView):
    def get(self, request):
        return Response([payment_dict(p) for p in Payment.objects.filter(payer=request.user)[:100]])

    @idempotent("payments.create")
    @transaction.atomic
    def post(self, request):
        """Bron uchun to'lovni qayta yaratish (masalan, avvalgisi bekor bo'lsa). Asosiy oqim: /bookings/{id}/confirm/."""
        from app.models.marketplace import Booking
        b = Booking.objects.select_for_update().filter(pk=request.data.get("booking"), client=request.user,
                                   status__in=("confirmed", "accepted", "reminded")).first()
        if b is None:
            return Response({"detail": "Tasdiqlangan bron topilmadi"}, status=400)
        candidates = b.payments.filter(status__in=("pending", "paid"))
        if not services.demo_checkout_enabled():
            candidates = candidates.exclude(provider="sandbox", status="pending")
        existing = candidates.first()
        if not existing:
            b.payments.filter(provider="sandbox", status="pending").update(status="cancelled")
        p = existing or services.create_payment(booking=b, payer=request.user)
        return Response(payment_dict(p), status=201)


class PaymentDetailView(APIView):
    def get(self, request, pk):
        p = Payment.objects.filter(pk=pk, payer=request.user).first()
        return Response(payment_dict(p)) if p else Response(status=404)


def _demo_sms_code(pk, message_id):
    digest = services.sandbox_signature(pk, "demo-sms:" + message_id)
    return f"{int(digest[:16], 16) % 1000000:06d}"


class DemoSMSView(APIView):
    """An ephemeral in-app inbox, isolated from the real SMS gateway."""
    def get(self, request, pk, message_id):
        if not services.demo_checkout_enabled():
            return Response(status=404)
        p = Payment.objects.filter(pk=pk, payer=request.user, provider="sandbox", status="pending").first()
        if not p or p.raw.get("message_id") != message_id:
            return Response({"detail": "Yangi sinov kodini oling."}, status=404)
        remaining = p.raw.get("until", 0) - int(time.time())
        if remaining <= 0 or p.raw.get("tries", 0) >= 5:
            return Response({"detail": "Yangi sinov kodini oling."}, status=410)
        response = Response({"sender": "HuquqBor", "code": _demo_sms_code(pk, message_id),
                             "expires_in": remaining, "amount": p.amount})
        response["Cache-Control"] = "private, no-store"
        return response


class DemoCheckoutView(APIView):
    """Local demo only. Neither card details nor bank messages are accepted."""
    @transaction.atomic
    def post(self, request, pk):
        if not services.demo_checkout_enabled():
            return Response(status=404)
        p = Payment.objects.select_for_update().filter(pk=pk, payer=request.user, provider="sandbox").first()
        if not p:
            return Response(status=404)
        if p.status == "paid":
            return Response(payment_dict(p))
        if p.status != "pending" or (p.booking_id and p.booking.status not in ("confirmed", "accepted", "reminded")) or (
                p.subscription_id and p.subscription.status != "pending") or not (p.booking_id or p.subscription_id):
            return Response({"detail": "To‘lovni tasdiqlab bo‘lmaydi."}, status=409)
        if not isinstance(request.data, dict) or set(request.data) - {"code"}:
            return Response(status=400)
        if "code" not in request.data:
            message_id = secrets.token_hex(16)
            code = _demo_sms_code(pk, message_id)
            p.raw = {"sandbox": True, "message_id": message_id, "until": int(time.time()) + 180,
                     "challenge": services.sandbox_signature(pk, code), "tries": 0}
            p.save(update_fields=["raw"])
            response = Response({"message_id": message_id})
            response["Cache-Control"] = "no-store"
            return response
        code = request.data["code"]
        if p.raw.get("until", 0) <= time.time() or p.raw.get("tries", 0) >= 5:
            return Response({"detail": "Yangi sinov kodini oling."}, status=400)
        if not (isinstance(code, str) and len(code) == 6 and code.isascii() and code.isdigit()
                and secrets.compare_digest(services.sandbox_signature(pk, code), p.raw.get("challenge", ""))):
            p.raw["tries"] += 1
            p.save(update_fields=["raw"])
            return Response({"detail": "Sinov kodi noto‘g‘ri."}, status=400)
        services.mark_paid(p, f"demo-{pk}", {"sandbox": True})
        return Response(payment_dict(p))


class CheckoutView(APIView):
    def post(self, request, pk):
        locale = request.headers.get("Accept-Language", "").lower()
        language = "ru" if locale.startswith("ru") else "uz" if locale.startswith("uz-cyrl") else "oz"
        try:
            return Response({"url": octo.start(pk, request.user, language)})
        except Payment.DoesNotExist:
            return Response(status=404)
        except octo.CheckoutError:
            return Response({"detail": "To‘lov sahifasini ochib bo‘lmadi."}, status=409)


class SyncPaymentView(APIView):
    def post(self, request, pk):
        p = Payment.objects.filter(pk=pk, payer=request.user, provider="octo").first()
        if not p:
            return Response(status=404)
        if p.status == "pending" and p.external_id:
            try:
                p = octo.reconcile(p)
            except octo.CheckoutError:
                return Response({"detail": "To‘lov holatini aniqlab bo‘lmadi."}, status=503)
        return Response(payment_dict(p))


@csrf_exempt
def webhook(request, provider):
    """POST /payments/webhook/{provider}/ — provayder imzosi tekshiriladi."""
    import json
    if request.method != "POST":
        return JsonResponse({"detail": "POST"}, status=405)
    body = request.body
    try:
        data = json.loads(body or b"{}")
    except ValueError:
        data = request.POST.dict()
    if not isinstance(data, dict):
        return JsonResponse({"ok": False}, status=400)
    if provider == "octo":
        try:
            octo.notify(data)
        except octo.CheckoutError:
            return JsonResponse({"ok": False}, status=400)
        return JsonResponse({"ok": True})
    if provider == "payme":
        if not services.verify_payme(request.headers.get("Authorization", "")):
            return JsonResponse({"id": data.get("id"), "error": {"code": -32504, "message": "Auth"}})
        return JsonResponse(services.payme_rpc(data))
    if provider == "click":
        if not services.verify_click(data):
            return JsonResponse({"error": -1, "error_note": "SIGN CHECK FAILED"})
        p = Payment.objects.filter(provider="click", pk=data.get("merchant_trans_id")).first()
        if p is None:
            return JsonResponse({"error": -5, "error_note": "Not found"})
        if str(data.get("action")) == "1" and str(data.get("error", "0")) == "0":
            services.mark_paid(p, str(data.get("click_trans_id", "")), data)
        return JsonResponse({"click_trans_id": data.get("click_trans_id"), "merchant_trans_id": p.id, "error": 0,
                             "error_note": "Success"})
    if provider == "uzum":
        if not services.verify_uzum(body, request.headers.get("X-Signature", "")):
            return JsonResponse({"status": "FAILED"}, status=401)
        p = Payment.objects.filter(provider="uzum", pk=data.get("order_id")).first()
        if p and data.get("status") == "CONFIRMED":
            services.mark_paid(p, str(data.get("transId", "")), data)
        return JsonResponse({"status": "OK"})
    return JsonResponse({"detail": "Noma'lum provayder"}, status=404)


class RefundsView(APIView):
    def get(self, request):
        from app.models.payments import Refund
        rows = Refund.objects.filter(payment__payer=request.user).select_related("payment")
        return Response([{"id": r.id, "payment": r.payment_id, "amount": r.amount, "reason": r.reason,
                          "status": r.status, "created_at": r.created_at} for r in rows])

    def post(self, request):
        """Mijoz to'g'ridan-to'g'ri qaytarish so'ramaydi — bronni bekor qiladi yoki nizo ochadi."""
        return Response({"detail": "Qaytarish bronni bekor qilish (/bookings/{id}/cancel/) yoki nizo orqali"}, status=400)


class DisputesView(APIView):
    def get(self, request):
        rows = Dispute.objects.filter(opened_by=request.user).select_related("booking")
        return Response([{"id": d.id, "booking": d.booking_id, "reason": d.get_reason_display(), "status": d.status,
                          "decision": d.get_decision_display() if d.decision else "", "decision_text": d.decision_text,
                          "due_at": d.due_at, "created_at": d.created_at} for d in rows])

    def post(self, request):
        from app.models.marketplace import Booking
        b = Booking.objects.filter(pk=request.data.get("booking"), client=request.user).first()
        if b is None:
            return Response(status=404)
        d = services.open_dispute(b, request.user, request.data.get("reason", "other"),
                                  str(request.data.get("description", "")), request.data.get("evidence", []))
        return Response({"id": d.id, "due_at": d.due_at}, status=201)


class PlansView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response([{"code": p.code, "audience": p.audience, "title": p.title, "price": p.price,
                          "price_note": None if p.price else "Narx kelishiladi (OQ-15)", "features": p.features,
                          "seats": p.seats} for p in Plan.objects.filter(is_active=True)])


class SubscribeView(APIView):
    def post(self, request):
        plan = Plan.objects.filter(code=request.data.get("plan"), is_active=True).first()
        if plan is None:
            return Response({"detail": "Tarif topilmadi"}, status=400)
        if plan.audience == "lawyer" and request.user.role != "lawyer":
            return Response({"detail": "Bu tarif advokatlar uchun"}, status=400)
        org = None
        if plan.audience == "business":
            m = request.user.memberships.filter(role="admin", status="active").select_related("org").first()
            if m is None:
                return Response({"detail": "Avval biznes kabinetini yarating"}, status=400)
            org = m.org
        sub, payment = services.subscribe(request.user, plan, org)
        audit("subscription.create", sub, f"Obuna: {plan.title}")
        return Response({"subscription": sub.id, "status": sub.status,
                         "payment": {"id": payment.id, "checkout_url": payment.checkout_url, "amount": payment.amount}
                         if payment else None}, status=201)


class MySubscriptionsView(APIView):
    def get(self, request):
        rows = Subscription.objects.filter(user=request.user).select_related("plan")
        return Response([{"id": s.id, "plan": s.plan.title, "status": s.status, "ends_at": s.ends_at} for s in rows])
