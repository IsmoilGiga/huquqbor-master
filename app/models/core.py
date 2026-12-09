"""Umumiy modellar: o'zgarmas audit jurnali, "Kim ko'rdi" jurnali, idempotentlik va bayram kunlari."""
from __future__ import annotations

from django.conf import settings
from django.db import models


class AppendOnlyError(Exception):
    pass


class AuditLog(models.Model):
    """F-15.2, NFR-09: barcha muhim harakatlar. Yozuv faqat qo'shiladi — tahrirlash va o'chirish taqiqlangan."""

    actor = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="+")
    actor_role = models.CharField(max_length=32, blank=True)
    action = models.CharField(max_length=64, db_index=True)
    object_type = models.CharField(max_length=64, blank=True)
    object_id = models.CharField(max_length=64, blank=True)
    owner_id = models.BigIntegerField(null=True, blank=True, db_index=True)   # kimning yozuvi (O'z ko'rish uchun)
    consent_id = models.BigIntegerField(null=True, blank=True)
    summary = models.CharField(max_length=255, blank=True)
    data = models.JSONField(default=dict, blank=True)
    ip = models.GenericIPAddressField(null=True, blank=True)
    at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-id"]

    def save(self, *args, **kwargs):
        if self.pk:
            raise AppendOnlyError("Audit jurnali o'zgarmas")
        super().save(*args, **kwargs)

    def delete(self, *args, **kwargs):
        raise AppendOnlyError("Audit jurnali o'zgarmas")


class AccessLog(models.Model):
    """F-1.5 "Kim ko'rdi": mijoz materialini boshqa shaxs ochgan har bir holat."""

    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="access_logs")
    viewer = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    object_type = models.CharField(max_length=64)
    object_id = models.CharField(max_length=64)
    object_title = models.CharField(max_length=255, blank=True)
    purpose = models.CharField(max_length=64, blank=True)
    consent_id = models.BigIntegerField(null=True, blank=True)
    allowed = models.BooleanField(default=True)
    at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class IdempotencyRecord(models.Model):
    """Idempotency-Key: POST /bookings/, /payments/, /documents/generate/ uchun majburiy."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    key = models.CharField(max_length=128)
    endpoint = models.CharField(max_length=128)
    status_code = models.PositiveSmallIntegerField(default=200)
    body = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["user", "key", "endpoint"], name="uniq_idempotency")]


class Holiday(models.Model):
    """Ish kunlari bo'yicha muddat hisobi uchun dam olish kunlari (legal QA yangilaydi)."""

    date = models.DateField(unique=True)
    title = models.CharField(max_length=128)
    is_estimate = models.BooleanField(default=False, help_text="Hayit sanalari oldindan taxminiy")

    class Meta:
        ordering = ["date"]

    def __str__(self):
        return f"{self.date} {self.title}"
