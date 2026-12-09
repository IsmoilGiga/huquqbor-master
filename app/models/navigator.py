"""E-2 huquqiy navigator: suhbat, xabar, sitata, fikr, advokat tasdiqlagan javob; E-11 ijtimoiy yordam."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from app.models.ai import CONFIDENCE
from app.models.legal import AREA_CHOICES

URGENCY = [("U0", "U0 · Axborot"), ("U1", "U1 · Muddat bor"), ("U2", "U2 · 72 soat ichida"), ("U3", "U3 · Darhol")]


class Conversation(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="conversations")
    title = models.CharField(max_length=200, blank=True)
    area = models.CharField(max_length=16, choices=AREA_CHOICES, default="general")
    urgency = models.CharField(max_length=2, choices=URGENCY, default="U0")
    deadline_risk = models.BooleanField(default=False)
    lawyer_needed = models.BooleanField(default=False)
    state_aid_possible = models.BooleanField(default=False)
    event_date = models.DateField(null=True, blank=True)
    lang = models.CharField(max_length=5, default="uz")
    script = models.CharField(max_length=4, default="latn")
    channel = models.CharField(max_length=12, default="web", choices=[("web", "Web"), ("telegram", "Telegram")])
    triage = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=12, default="open", choices=[("open", "Ochiq"), ("resolved", "Hal bo'ldi"),
                                                                     ("archived", "Arxiv")])
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]


class Message(models.Model):
    conversation = models.ForeignKey(Conversation, on_delete=models.CASCADE, related_name="messages")
    role = models.CharField(max_length=10, choices=[("user", "Foydalanuvchi"), ("assistant", "HuquqBor AI")])
    text = models.TextField()
    payload = models.JSONField(default=dict, blank=True)
    confidence_level = models.CharField(max_length=16, choices=CONFIDENCE, blank=True)
    ai_generated = models.BooleanField(default=False)
    checked_at = models.DateField(null=True, blank=True)
    ai_output = models.ForeignKey("app.AIOutput", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class Citation(models.Model):
    """D-01 ga bog'langan da'vo: akt versiyasi, modda, iqtibos va tekshirilganlik belgisi (AI-03)."""
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="citations")
    claim_index = models.PositiveSmallIntegerField(default=0)
    claim = models.TextField(blank=True)
    article = models.ForeignKey("app.Article", on_delete=models.PROTECT)
    version = models.ForeignKey("app.ActVersion", on_delete=models.PROTECT)
    quote = models.TextField()
    quote_start = models.IntegerField(default=-1)
    quote_end = models.IntegerField(default=-1)
    verified = models.BooleanField(default=False)

    class Meta:
        ordering = ["message_id", "claim_index"]


class AnswerFeedback(models.Model):
    KINDS = [("error", "Xato haqida xabar"), ("helpful", "Foydali"), ("not_helpful", "Foydasiz"),
             ("next_step_clear", "Keyingi qadam aniq"), ("resolved", "Masala hal bo'ldi")]
    message = models.ForeignKey(Message, on_delete=models.CASCADE, related_name="feedback")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    kind = models.CharField(max_length=16, choices=KINDS)
    comment = models.TextField(blank=True)
    status = models.CharField(max_length=12, default="new", choices=[("new", "Yangi"), ("reviewed", "Ko'rildi")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class ApprovedAnswer(models.Model):
    """F-2.6: ixtisoslikdagi advokat yoki legal QA tasdiqlagan javob."""
    message = models.OneToOneField(Message, on_delete=models.CASCADE, related_name="approval")
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT)
    corrected_text = models.TextField(blank=True)
    area = models.CharField(max_length=16, choices=AREA_CHOICES, default="general")
    approved_at = models.DateTimeField(auto_now_add=True)


class ProBonoPartner(models.Model):
    """P-6: NNT va yuridik klinikalar (3-bosqich)."""
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=16, default="nnt", choices=[("nnt", "NNT"), ("clinic", "Yuridik klinika")])
    areas = models.JSONField(default=list)
    regions = models.JSONField(default=list)
    contact = models.CharField(max_length=200, blank=True)
    url = models.URLField(blank=True)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                             related_name="probono_partner")
    accepts = models.BooleanField(default=True)
    is_demo = models.BooleanField(default=False)


class Referral(models.Model):
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="referrals")
    partner = models.ForeignKey(ProBonoPartner, on_delete=models.PROTECT, related_name="referrals")
    conversation = models.ForeignKey(Conversation, null=True, blank=True, on_delete=models.SET_NULL)
    brief = models.JSONField(default=dict)
    consent_id = models.BigIntegerField(null=True, blank=True)
    status = models.CharField(max_length=12, default="sent", choices=[("sent", "Yuborildi"), ("accepted", "Qabul qilindi"),
                                                                     ("declined", "Rad etildi"), ("closed", "Yopildi")])
    created_at = models.DateTimeField(auto_now_add=True)


class LegalAidCheck(models.Model):
    """F-11.1: davlat hisobidan yuridik yordam huquqini savolnoma bilan tekshirish."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL)
    answers = models.JSONField(default=dict)
    result = models.CharField(max_length=12, choices=[("likely", "Ehtimoli yuqori"), ("maybe", "Tekshirish kerak"),
                                                      ("unlikely", "Ehtimoli past")])
    reasons = models.JSONField(default=list)
    created_at = models.DateTimeField(auto_now_add=True)
