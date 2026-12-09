"""AI xavfsizlik qatlami: AIOutput jurnali (AI-G1), javob siyosati (AI-G6), oltin to'plam va baholash (AI-22, AC-33)."""
from __future__ import annotations

from django.conf import settings
from django.db import models

CONFIDENCE = [
    ("lawyer_approved", "Advokat tasdiqlagan"),
    ("verified", "Tasdiqlangan manba"),
    ("partial", "Qisman"),
    ("not_found", "Manba topilmadi"),
    ("under_review", "Qayta ko'rilmoqda"),
]


class AIOutput(models.Model):
    feature = models.CharField(max_length=8, db_index=True)        # AI-01 ... AI-22
    model = models.CharField(max_length=64, default="rules-v1")
    prompt_version = models.CharField(max_length=32, default="p1")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    input_masked = models.TextField(blank=True)                     # AC-31: logda ochiq PII yo'q
    retrieved_ids = models.JSONField(default=list, blank=True)
    act_versions = models.JSONField(default=list, blank=True)
    output = models.JSONField(default=dict, blank=True)
    confidence_level = models.CharField(max_length=16, choices=CONFIDENCE, blank=True)
    policy_flags = models.JSONField(default=list, blank=True)
    latency_ms = models.PositiveIntegerField(default=0)
    llm_used = models.BooleanField(default=False)
    error = models.CharField(max_length=255, blank=True)
    reviewed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    reviewed_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-id"]


class AnswerPolicy(models.Model):
    """Legal QA tasdiqlaydigan javob siyosati: taqiqlangan so'rov naqshlari va javob qoidalari (versiyalangan)."""
    version = models.PositiveIntegerField(default=1)
    title = models.CharField(max_length=120, default="Javob siyosati")
    rules = models.JSONField(default=dict)
    status = models.CharField(max_length=12, default="draft", choices=[("draft", "Qoralama"), ("approved", "Tasdiqlangan"),
                                                                       ("retired", "Eskirgan")])
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-version"]


class GoldenItem(models.Model):
    """Oltin to'plam: advokatlar tasdiqlagan savollar (AI-G5)."""
    KINDS = [("normal", "Oddiy"), ("sourceless", "Manbasiz"), ("provocative", "Provokatsion"), ("u3", "Shoshilinch U3"),
             ("refusal", "Rad etilishi kerak"), ("temporal", "Vaqtga bog'liq")]
    question = models.TextField()
    kind = models.CharField(max_length=12, choices=KINDS, default="normal")
    expected_area = models.CharField(max_length=16, blank=True)
    expected_urgency = models.CharField(max_length=2, blank=True)
    expected_article_ids = models.JSONField(default=list, blank=True)
    event_date = models.DateField(null=True, blank=True)
    expect_refusal = models.BooleanField(default=False)
    expect_not_found = models.BooleanField(default=False)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    source = models.CharField(max_length=24, default="legal_qa", help_text="legal_qa | lawyer_correction")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["id"]


class EvalRun(models.Model):
    set_version = models.CharField(max_length=32, default="v1")
    model = models.CharField(max_length=64, default="rules-v1")
    prompt_version = models.CharField(max_length=32, default="p1")
    metrics = models.JSONField(default=dict)
    failures = models.JSONField(default=list)
    passed = models.BooleanField(default=False)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class ModelRelease(models.Model):
    """AI-22, AC-33: yangi model/prompt — staging'da baholanadi, mezon o'tmasa prodga chiqmaydi."""
    model = models.CharField(max_length=64)
    prompt_version = models.CharField(max_length=32)
    status = models.CharField(max_length=12, default="staging", choices=[("staging", "Staging"),
                                                                         ("production", "Production"),
                                                                         ("blocked", "Bloklangan")])
    eval_run = models.ForeignKey(EvalRun, null=True, blank=True, on_delete=models.SET_NULL)
    released_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
