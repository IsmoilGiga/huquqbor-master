from __future__ import annotations

from django.conf import settings
from django.db import models


class FraudSignal(models.Model):
    """AI-18: soxta advokat, soxta sharh, to'lov naqshlari; A2 — profil vaqtincha yashiriladi, bloklash — moderator."""
    object_type = models.CharField(max_length=32)
    object_id = models.BigIntegerField()
    kind = models.CharField(max_length=32)
    score = models.FloatField(default=0.5)
    details = models.JSONField(default=dict)
    status = models.CharField(max_length=10, default="open", choices=[("open", "Ochiq"), ("confirmed", "Tasdiqlandi"),
                                                                     ("dismissed", "Rad etildi")])
    auto_action = models.CharField(max_length=64, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
