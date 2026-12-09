from __future__ import annotations

from django.conf import settings
from django.db import models


class Notification(models.Model):
    """AI-19 bildirishnoma agenti: kanal tanlash, sokin soatlar, zaxira kanal (NFR-16)."""
    KINDS = [("deadline", "Muddat"), ("hearing", "Sud majlisi"), ("booking", "Bron"), ("law_change", "Qonun o'zgarishi"),
             ("payment", "To'lov"), ("review", "Sharh"), ("system", "Tizim"), ("emergency", "Shoshilinch")]
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications")
    kind = models.CharField(max_length=12, choices=KINDS, default="system")
    title = models.CharField(max_length=200)
    body = models.TextField(blank=True)
    data = models.JSONField(default=dict, blank=True)
    related_type = models.CharField(max_length=32, blank=True)
    related_id = models.BigIntegerField(null=True, blank=True)
    critical = models.BooleanField(default=False)
    channels = models.JSONField(default=list)               # urinilgan kanallar
    delivered_via = models.CharField(max_length=10, blank=True)
    status = models.CharField(max_length=10, default="pending", choices=[("pending", "Kutilmoqda"), ("sent", "Yuborildi"),
                                                                        ("deferred", "Kechiktirildi"), ("failed", "Xato")])
    scheduled_for = models.DateTimeField(null=True, blank=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    read_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
