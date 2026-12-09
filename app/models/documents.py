"""E-4 hujjat tahlili va E-5 hujjat konstruktori (D-05, D-09)."""
from __future__ import annotations

from django.conf import settings
from django.db import models

from app.models.legal import AREA_CHOICES

SEVERITY = [("high", "Yuqori"), ("medium", "O'rta"), ("low", "Past"), ("info", "Ma'lumot")]


class Document(models.Model):
    KINDS = [("contract", "Shartnoma"), ("order", "Buyruq"), ("claim", "Ariza / talabnoma"),
             ("court", "Sud hujjati"), ("evidence", "Dalil"), ("other", "Boshqa")]
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="documents")
    org = models.ForeignKey("app.Organization", null=True, blank=True, on_delete=models.SET_NULL, related_name="documents")
    case = models.ForeignKey("app.Case", null=True, blank=True, on_delete=models.SET_NULL, related_name="documents")
    title = models.CharField(max_length=255)
    kind = models.CharField(max_length=12, choices=KINDS, default="contract")
    file_ref = models.CharField(max_length=255, blank=True)          # shifrlangan fayl
    filename = models.CharField(max_length=255, blank=True)
    mime = models.CharField(max_length=100, blank=True)
    size = models.PositiveIntegerField(default=0)
    pages = models.PositiveIntegerField(default=0)
    sha256 = models.CharField(max_length=64, blank=True)
    status = models.CharField(max_length=12, default="uploaded", choices=[
        ("pending", "Yuklanmoqda"), ("uploaded", "Yuklandi"), ("ready", "Tayyor"), ("rejected", "Rad etildi")])
    rejected_reason = models.CharField(max_length=255, blank=True)
    macros_removed = models.BooleanField(default=False)
    text_enc = models.TextField(blank=True)                          # ajratilgan matn — shifrlangan
    page_confidence = models.JSONField(default=list, blank=True)     # AC-10: [0.97, 0.82, ...]
    ocr_confidence = models.FloatField(default=1.0)
    lang = models.CharField(max_length=5, default="uz")
    script = models.CharField(max_length=4, default="latn")
    version_of = models.ForeignKey("self", null=True, blank=True, on_delete=models.SET_NULL, related_name="versions")
    created_at = models.DateTimeField(auto_now_add=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-id"]

    def __str__(self):
        return self.title

    @property
    def text(self) -> str:
        from app.services.security import decrypt_text
        return decrypt_text(self.text_enc)

    def set_text(self, value: str):
        from app.services.security import encrypt_text
        self.text_enc = encrypt_text(value)


class Analysis(models.Model):
    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="analyses")
    status = models.CharField(max_length=12, default="running", choices=[("running", "Bajarilmoqda"), ("done", "Tayyor"),
                                                                        ("failed", "Xato")])
    clauses = models.JSONField(default=list)              # [{ref, title, start, end, page}]
    summary = models.JSONField(default=dict)
    duration_ms = models.PositiveIntegerField(default=0)
    ai_output = models.ForeignKey("app.AIOutput", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class Finding(models.Model):
    analysis = models.ForeignKey(Analysis, on_delete=models.CASCADE, related_name="findings")
    clause_ref = models.CharField(max_length=32, blank=True)
    risk_type = models.CharField(max_length=24)
    severity = models.CharField(max_length=8, choices=SEVERITY, default="medium")
    title = models.CharField(max_length=255)
    explanation = models.TextField()
    excerpt = models.TextField(blank=True)
    span_start = models.IntegerField(default=-1)
    span_end = models.IntegerField(default=-1)
    page = models.PositiveIntegerField(default=1)
    norm_article = models.ForeignKey("app.Article", null=True, blank=True, on_delete=models.SET_NULL)
    recommendation = models.TextField(blank=True)

    class Meta:
        ordering = ["id"]


class Obligation(models.Model):
    """AI-07: kim, nima, qachon, qancha → vazifa va kalendar qoralamasi (AC-12: tasdiqsiz qo'shilmaydi)."""
    analysis = models.ForeignKey(Analysis, on_delete=models.CASCADE, related_name="obligations")
    party = models.CharField(max_length=120, blank=True)
    action = models.CharField(max_length=255)
    due_date = models.DateField(null=True, blank=True)
    due_text = models.CharField(max_length=120, blank=True)
    amount = models.CharField(max_length=64, blank=True)
    clause_ref = models.CharField(max_length=32, blank=True)
    excerpt = models.TextField(blank=True)
    added_to_calendar_at = models.DateTimeField(null=True, blank=True)
    deadline = models.ForeignKey("app.Deadline", null=True, blank=True, on_delete=models.SET_NULL)

    class Meta:
        ordering = ["due_date", "id"]


class Comparison(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    doc_a = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="+")
    doc_b = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="+")
    result = models.JSONField(default=dict)
    created_at = models.DateTimeField(auto_now_add=True)


class Template(models.Model):
    KINDS = [("ariza", "Ariza"), ("talabnoma", "Talabnoma"), ("shikoyat", "Shikoyat"), ("shartnoma", "Shartnoma"),
             ("ishonchnoma", "Ishonchnoma"), ("boshqa", "Boshqa")]
    code = models.SlugField(max_length=64, unique=True)
    area = models.CharField(max_length=16, choices=AREA_CHOICES)
    kind = models.CharField(max_length=12, choices=KINDS)
    title = models.CharField(max_length=200)
    description = models.TextField(blank=True)
    filing_place = models.CharField(max_length=255, blank=True)
    state_duty_url = models.URLField(blank=True)
    attachments = models.JSONField(default=list, blank=True)
    is_premium = models.BooleanField(default=False)

    class Meta:
        ordering = ["area", "title"]

    def __str__(self):
        return self.title

    @property
    def current(self):
        return self.versions.filter(status="approved").order_by("-version").first()


class TemplateVersion(models.Model):
    """Legal QA tasdiqlagan versiya; AI shablon matnini o'zgartirmaydi (AI-09)."""
    template = models.ForeignKey(Template, on_delete=models.CASCADE, related_name="versions")
    version = models.PositiveIntegerField(default=1)
    body = models.TextField(help_text="{{maydon}} — savolnoma javobi bilan almashtiriladi")
    fields = models.JSONField(default=list)        # [{name,label,type,required,help,options,placeholder}]
    rules = models.JSONField(default=list)         # ziddiyat qoidalari: [{"type":"date_order","a":"start","b":"end"}]
    law_refs = models.JSONField(default=list)      # [{"act_id":..,"article_no":..,"label":..}]
    law_act_ids = models.JSONField(default=list)
    status = models.CharField(max_length=14, default="draft", choices=[("draft", "Qoralama"), ("approved", "Tasdiqlangan"),
                                                                      ("under_review", "Qayta ko'rilmoqda"),
                                                                      ("retired", "Eskirgan")])
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    valid_from = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["template_id", "-version"]
        constraints = [models.UniqueConstraint(fields=["template", "version"], name="uniq_template_version")]


class GeneratedDocument(models.Model):
    owner = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="generated_documents")
    template_version = models.ForeignKey(TemplateVersion, on_delete=models.PROTECT)
    case = models.ForeignKey("app.Case", null=True, blank=True, on_delete=models.SET_NULL)
    title = models.CharField(max_length=255)
    answers = models.JSONField(default=dict)
    missing_fields = models.JSONField(default=list)
    conflicts = models.JSONField(default=list)
    body_enc = models.TextField(blank=True)
    is_draft = models.BooleanField(default=True)          # AC-14: QORALAMA suv belgisi
    lawyer_review_requested = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    @property
    def body(self) -> str:
        from app.services.security import decrypt_text
        return decrypt_text(self.body_enc)
