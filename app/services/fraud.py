"""AI-18 firibgarlik va sharh nazorati (anomaliya qoidalari)."""
from __future__ import annotations

import re
from datetime import timedelta

from django.utils import timezone

from app.services import ai_gateway as gateway

from app.models.backoffice import FraudSignal

SPAM = [r"https?://", r"t\.me/", r"\+?998\d{9}", r"chegirma", r"aksiya", r"pul\s+qaytar", r"telegram\s+kanal"]


def check_review(review) -> list[FraudSignal]:
    signals = []
    text = (review.text or "").lower()
    if any(re.search(p, text) for p in SPAM):
        signals.append(("review_spam", 0.8, {"reason": "Havola, telefon yoki reklama matni"}))
    from app.models.marketplace import Review
    recent = Review.objects.filter(provider=review.provider, created_at__gte=timezone.now() - timedelta(hours=24)).count()
    if recent >= 5:
        signals.append(("review_burst", 0.6, {"reviews_24h": recent}))
    dup = Review.objects.filter(text=review.text).exclude(pk=review.pk).exists() if len(text) > 20 else False
    if dup:
        signals.append(("review_duplicate", 0.7, {"reason": "Bir xil matnli sharh"}))
    out = [FraudSignal.objects.create(object_type="Review", object_id=review.id, kind=k, score=s, details=d)
           for k, s, d in signals]
    if out:
        gateway.record("AI-18", input_text=f"[review {review.id}]", output={"signals": [o.kind for o in out]})
    return out


def check_provider(provider) -> list[FraudSignal]:
    """Profil naqshlari: reestrda yo'q litsenziya, ko'p bekor qilish. Yuqori ballda profil vaqtincha yashiriladi (A2)."""
    signals = []
    last = provider.checks.first()
    if last and last.result == "not_found":
        signals.append(("license_not_found", 0.9, {"license_no": provider.license_no}))
    if provider.lawyer_cancellations >= 5:
        signals.append(("many_cancellations", 0.5, {"count": provider.lawyer_cancellations}))
    out = []
    for kind, score, details in signals:
        sig = FraudSignal.objects.create(object_type="ProviderProfile", object_id=provider.id, kind=kind, score=score,
                                         details=details)
        if score >= 0.85 and provider.status == "verified":
            provider.status, provider.status_note = "suspended", "Firibgarlik signali — moderator tekshiradi"
            provider.save(update_fields=["status", "status_note"])
            sig.auto_action = "profile_hidden"
            sig.save(update_fields=["auto_action"])
        out.append(sig)
    return out


def check_payment(payment) -> list[FraudSignal]:
    from app.models.payments import Payment
    n = Payment.objects.filter(payer=payment.payer, created_at__gte=timezone.now() - timedelta(hours=1)).count()
    if n >= 6:
        return [FraudSignal.objects.create(object_type="Payment", object_id=payment.id, kind="payment_burst", score=0.6,
                                           details={"payments_1h": n})]
    return []
