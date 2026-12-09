"""E-9 ish yuritish: ish kartasi, vazifalar, voqealar, dalillar, muddat qoidalari (D-08) va muddatlar, sud majlislari."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from app.models.legal import AREA_CHOICES


class Case(models.Model):
    STATUS = [("open", "Ochiq"), ("in_progress", "Jarayonda"), ("waiting", "Javob kutilmoqda"), ("court", "Sudda"),
              ("closed", "Yopilgan")]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="cases")
    lawyer = models.ForeignKey("app.ProviderProfile", null=True, blank=True, on_delete=models.SET_NULL,
                               related_name="cases")
    org = models.ForeignKey("app.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="cases")
    conversation = models.ForeignKey("app.Conversation", null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=200)
    area = models.CharField(max_length=16, choices=AREA_CHOICES, default="general")
    status = models.CharField(max_length=12, choices=STATUS, default="open")
    description = models.TextField(blank=True)
    court_case_no = models.CharField(max_length=64, blank=True)
    court_name = models.CharField(max_length=200, blank=True)
    lawyer_status_note = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]

    @property
    def my_sud_url(self) -> str:
        return "https://my.sud.uz" if not self.court_case_no else f"https://my.sud.uz/?case={self.court_case_no}"


class CaseTask(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    due_at = models.DateField(null=True, blank=True)
    assignee = models.CharField(max_length=8, default="client", choices=[("client", "Mijoz"), ("lawyer", "Advokat")])
    done = models.BooleanField(default=False)
    source = models.CharField(max_length=12, default="user", choices=[("user", "Foydalanuvchi"), ("summary", "Xulosa"),
                                                                     ("ai", "AI")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["done", "due_at", "id"]


class CaseEvent(models.Model):
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="events")
    kind = models.CharField(max_length=12, default="note", choices=[
        ("note", "Eslatma"), ("document", "Hujjat"), ("hearing", "Sud majlisi"), ("deadline", "Muddat"),
        ("booking", "Konsultatsiya"), ("status", "Holat"), ("fact", "Fakt"), ("integration", "Integratsiya")])
    title = models.CharField(max_length=255)
    details = models.TextField(blank=True)
    at = models.DateField()
    source = models.CharField(max_length=12, default="user", choices=[("user", "Foydalanuvchi"),
                                                                     ("integration", "Integratsiya"), ("ai", "AI")])
    document = models.ForeignKey("app.Document", null=True, blank=True, on_delete=models.SET_NULL)
    is_evidence = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["at", "id"]


class DeadlineRule(models.Model):
    """Muddat qoidasi: advokat yozadi va tasdiqlaydi (FB-14, BR-11). AI faqat boshlang'ich sanani topadi."""
    code = models.SlugField(max_length=64, unique=True)
    area = models.CharField(max_length=16, choices=AREA_CHOICES)
    title = models.CharField(max_length=200)
    trigger = models.CharField(max_length=200, help_text="Muddat qaysi voqeadan boshlanadi")
    keywords = models.JSONField(default=list, blank=True)

    class Meta:
        ordering = ["area", "title"]

    def __str__(self):
        return self.title

    @property
    def current(self):
        return self.versions.filter(status="approved").order_by("-version").first()


class RuleVersion(models.Model):
    UNITS = [("day", "kalendar kun"), ("working_day", "ish kuni"), ("week", "hafta"), ("month", "oy"), ("year", "yil")]
    rule = models.ForeignKey(DeadlineRule, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField(default=1)
    period = models.PositiveIntegerField()
    unit = models.CharField(max_length=12, choices=UNITS)
    calendar_type = models.CharField(max_length=10, default="calendar", choices=[("calendar", "Kalendar"),
                                                                                 ("working", "Ish kunlari")])
    norm_ref = models.CharField(max_length=255)
    act = models.ForeignKey("app.LegalAct", null=True, blank=True, on_delete=models.SET_NULL)
    article_no = models.CharField(max_length=24, blank=True)
    status = models.CharField(max_length=14, default="draft", choices=[("draft", "Qoralama"), ("approved", "Tasdiqlangan"),
                                                                      ("under_review", "Qayta ko'rilmoqda"),
                                                                      ("retired", "Eskirgan")])
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    note = models.CharField(max_length=255, blank=True)

    class Meta:
        ordering = ["rule_id", "-version"]


class Deadline(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="deadlines")
    case = models.ForeignKey(Case, null=True, blank=True, on_delete=models.CASCADE, related_name="deadlines")
    rule_version = models.ForeignKey(RuleVersion, null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=255)
    start_date = models.DateField(null=True, blank=True)
    due_at = models.DateField()
    due_time = models.TimeField(null=True, blank=True)
    source = models.CharField(max_length=12, default="rule", choices=[("rule", "Qoida"), ("obligation", "Shartnoma"),
                                                                     ("manual", "Qo'lda"), ("hearing", "Sud majlisi")])
    estimated = models.BooleanField(default=True)
    note = models.CharField(max_length=255, blank=True)
    reminders_sent = models.JSONField(default=list, blank=True)    # ["7d","3d","1d","2h"]
    done = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["due_at"]


class Hearing(models.Model):
    """F-9.5: sud ishi raqami va majlis — qo'lda; my.sud.uz havolasi; 7/3/1 kun eslatma (AC-29)."""
    case = models.ForeignKey(Case, on_delete=models.CASCADE, related_name="hearings")
    at = models.DateTimeField()
    court = models.CharField(max_length=200, blank=True)
    room = models.CharField(max_length=32, blank=True)
    note = models.CharField(max_length=255, blank=True)
    source = models.CharField(max_length=12, default="user")
    deadline = models.OneToOneField(Deadline, null=True, blank=True, on_delete=models.SET_NULL, related_name="hearing")

    class Meta:
        ordering = ["at"]
