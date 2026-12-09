"""E-14 to'lov va obuna (D-10). Konsultatsiya to'lovi advokatlik tuzilmasining merchant hisobiga tushadi [S22]."""
from __future__ import annotations

from django.conf import settings
from django.db import models


class Plan(models.Model):
    AUDIENCE = [("client", "Fuqaro"), ("lawyer", "Advokat"), ("business", "Biznes")]
    code = models.SlugField(max_length=32, unique=True)
    audience = models.CharField(max_length=10, choices=AUDIENCE)
    title = models.CharField(max_length=80)
    price = models.PositiveIntegerField(null=True, blank=True, help_text="So'm/oy; OQ-15 dan keyin belgilanadi")
    period_days = models.PositiveSmallIntegerField(default=30)
    features = models.JSONField(default=list)
    seats = models.PositiveSmallIntegerField(default=1)
    is_active = models.BooleanField(default=True)
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ["audience", "order"]


class Subscription(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name="subscriptions")
    org = models.ForeignKey("app.Organization", null=True, blank=True, on_delete=models.CASCADE, related_name="subscriptions")
    plan = models.ForeignKey(Plan, on_delete=models.PROTECT)
    status = models.CharField(max_length=10, default="pending", choices=[("pending", "To'lov kutilmoqda"),
                                                                         ("active", "Faol"), ("expired", "Tugagan"),
                                                                         ("cancelled", "Bekor")])
    started_at = models.DateTimeField(null=True, blank=True)
    ends_at = models.DateTimeField(null=True, blank=True)
    seats = models.PositiveSmallIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Payment(models.Model):
    PROVIDERS = [("octo", "OCTO"), ("payme", "Payme"), ("click", "Click"), ("uzum", "Uzum"), ("sandbox", "Sinov (sandbox)")]
    STATUS = [("created", "Yaratildi"), ("pending", "Kutilmoqda"), ("paid", "To'landi"), ("failed", "Xato"),
              ("cancelled", "Bekor"), ("refunded", "Qaytarildi"), ("partially_refunded", "Qisman qaytarildi")]
    booking = models.ForeignKey("app.Booking", null=True, blank=True, on_delete=models.SET_NULL,
                                related_name="payments")
    subscription = models.ForeignKey(Subscription, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="payments")
    payer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="payments")
    provider = models.CharField(max_length=10, choices=PROVIDERS, default="octo")
    merchant_id = models.CharField(max_length=64, blank=True, help_text="Advokatlik tuzilmasining merchant hisobi")
    recipient = models.CharField(max_length=200, blank=True)
    amount = models.PositiveIntegerField()
    currency = models.CharField(max_length=3, default="UZS")
    status = models.CharField(max_length=20, choices=STATUS, default="created", db_index=True)
    external_id = models.CharField(max_length=64, blank=True, db_index=True)
    checkout_url = models.CharField(max_length=500, blank=True)
    raw = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    paid_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]


class Refund(models.Model):
    payment = models.ForeignKey(Payment, on_delete=models.CASCADE, related_name="refunds")
    amount = models.PositiveIntegerField()
    reason = models.CharField(max_length=255)
    status = models.CharField(max_length=10, default="done", choices=[("pending", "Kutilmoqda"), ("done", "Bajarildi"),
                                                                      ("failed", "Xato")])
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)


class Dispute(models.Model):
    """Oqim H: kelmadi / sifat / narx → moderator ikki tomon dalillarini ko'radi (≤ 3 ish kuni)."""
    REASONS = [("no_show", "Advokat kelmadi"), ("quality", "Sifat"), ("price", "Narx"), ("other", "Boshqa")]
    booking = models.ForeignKey("app.Booking", on_delete=models.CASCADE, related_name="disputes")
    opened_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    reason = models.CharField(max_length=10, choices=REASONS)
    description = models.TextField(blank=True)
    evidence_document_ids = models.JSONField(default=list)
    lawyer_response = models.TextField(blank=True)
    status = models.CharField(max_length=10, default="open", choices=[("open", "Ko'rib chiqilmoqda"), ("decided", "Qaror")])
    decision = models.CharField(max_length=16, blank=True, choices=[("refund_full", "To'liq qaytarish"),
                                                                    ("refund_partial", "Qisman qaytarish"),
                                                                    ("rejected", "Rad etildi")])
    decision_text = models.TextField(blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    decided_at = models.DateTimeField(null=True, blank=True)
    due_at = models.DateField(null=True, blank=True)
    ethics_escalation = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
