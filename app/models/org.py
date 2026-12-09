"""E-12 biznes kabineti: kompaniya, xodimlar va rollar, shartnomalar portfeli, majburiyatlar, kelishish jarayoni,
advokat soatlari paketi."""
from __future__ import annotations

from django.conf import settings
from django.db import models


class Organization(models.Model):
    name = models.CharField(max_length=200)
    tin = models.CharField(max_length=16, blank=True)
    plan = models.CharField(max_length=24, default="business_free")
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.name


class Member(models.Model):
    ROLES = [("admin", "Admin"), ("lawyer", "Yurist"), ("manager", "Menejer"), ("viewer", "Ko'ruvchi")]
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="members")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.CASCADE,
                             related_name="memberships")
    invited_phone = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=8, choices=ROLES, default="viewer")
    status = models.CharField(max_length=8, default="active", choices=[("invited", "Taklif qilingan"),
                                                                      ("active", "Faol"), ("removed", "Chiqarilgan")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [models.UniqueConstraint(fields=["org", "user"], name="uniq_org_member")]


class Contract(models.Model):
    STATUS = [("draft", "Qoralama"), ("review", "Kelishuvda"), ("approved", "Tasdiqlangan"), ("active", "Amalda"),
              ("expired", "Muddati tugagan"), ("terminated", "Bekor qilingan")]
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="contracts")
    title = models.CharField(max_length=200)
    counterparty = models.CharField(max_length=200)
    document = models.ForeignKey("app.Document", null=True, blank=True, on_delete=models.SET_NULL)
    value = models.BigIntegerField(null=True, blank=True)
    currency = models.CharField(max_length=3, default="UZS")
    start_date = models.DateField(null=True, blank=True)
    end_date = models.DateField(null=True, blank=True)
    auto_renewal = models.BooleanField(default=False)
    notice_days = models.PositiveSmallIntegerField(default=30)
    status = models.CharField(max_length=10, choices=STATUS, default="draft")
    risk_level = models.CharField(max_length=8, blank=True)
    owner = models.ForeignKey(Member, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["end_date", "id"]


class ContractObligation(models.Model):
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name="obligations")
    party = models.CharField(max_length=120, blank=True)
    action = models.CharField(max_length=255)
    due_date = models.DateField(null=True, blank=True)
    amount = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=8, default="open", choices=[("open", "Ochiq"), ("done", "Bajarildi"),
                                                                    ("overdue", "Kechikkan")])


class Approval(models.Model):
    """F-12.3: kelishish (review/approval) jarayoni."""
    contract = models.ForeignKey(Contract, on_delete=models.CASCADE, related_name="approvals")
    step = models.PositiveSmallIntegerField(default=1)
    approver = models.ForeignKey(Member, on_delete=models.CASCADE, related_name="approvals")
    decision = models.CharField(max_length=10, default="pending", choices=[("pending", "Kutilmoqda"),
                                                                          ("approved", "Tasdiqladi"),
                                                                          ("changes", "O'zgartirish so'radi"),
                                                                          ("rejected", "Rad etdi")])
    comment = models.TextField(blank=True)
    decided_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["contract_id", "step"]


class HoursPackage(models.Model):
    """F-12.4: advokat soatlari paketi (obuna)."""
    org = models.ForeignKey(Organization, on_delete=models.CASCADE, related_name="hours_packages")
    provider = models.ForeignKey("app.ProviderProfile", on_delete=models.PROTECT)
    hours_total = models.PositiveSmallIntegerField(default=10)
    hours_used = models.FloatField(default=0)
    period_start = models.DateField()
    period_end = models.DateField()
    price = models.PositiveIntegerField(null=True, blank=True)
