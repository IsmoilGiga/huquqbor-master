"""E-3: qonunchilik bazasi (D-01, D-02): akt → tahrir (amal qilish davri bilan) → modda → qidiruv bo'lagi."""
from __future__ import annotations

from django.conf import settings
from django.db import models

AREA_CHOICES = [
    ("labor", "Mehnat"), ("family", "Oila"), ("housing", "Uy-joy va ijara"), ("consumer", "Iste'molchi huquqlari"),
    ("business", "Kichik biznes shartnomalari"), ("civil", "Fuqarolik"), ("procedure", "Sud va protsess"),
    ("criminal", "Ushlanish va jinoyat ishi"), ("legal_aid", "Davlat yuridik yordami"), ("advocacy", "Advokatura"),
    ("general", "Umumiy"),
]
AREA_LABELS = dict(AREA_CHOICES)
MVP_AREAS = ("labor", "family", "housing", "consumer", "business")


class LegalAct(models.Model):
    KINDS = [("kodeks", "Kodeks"), ("qonun", "Qonun"), ("qaror", "Qaror"), ("farmon", "Farmon"),
             ("plenum", "Oliy sud Plenumi qarori"), ("nizom", "Nizom")]
    act_no = models.CharField(max_length=64, blank=True)
    kind = models.CharField(max_length=16, choices=KINDS, default="qonun")
    title = models.CharField(max_length=300)
    short_title = models.CharField(max_length=120, blank=True)
    lang = models.CharField(max_length=5, default="uz")
    area = models.CharField(max_length=16, choices=AREA_CHOICES, default="general", db_index=True)
    source_url = models.URLField(max_length=500, blank=True)
    is_demo = models.BooleanField(default=False, help_text="Demo matn — Lex.uz importidan keyin almashtiriladi")
    is_official = models.BooleanField(default=True, help_text="DS-2: rasmiy matn; tarjima/sharh — False")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["title"]

    def __str__(self):
        return self.short_title or self.title


class ActVersion(models.Model):
    act = models.ForeignKey(LegalAct, on_delete=models.CASCADE, related_name="versions")
    label = models.CharField(max_length=120, blank=True)
    valid_from = models.DateField()
    valid_to = models.DateField(null=True, blank=True)
    source_url = models.URLField(max_length=500, blank=True)
    text_hash = models.CharField(max_length=64, blank=True)
    checked_at = models.DateTimeField(null=True, blank=True)
    status = models.CharField(max_length=12, default="active", choices=[("active", "Amalda"), ("superseded", "Eskirgan")])
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["act_id", "-valid_from"]

    def __str__(self):
        return f"{self.act} — {self.label or self.valid_from}"

    def covers(self, day) -> bool:
        return self.valid_from <= day and (self.valid_to is None or day < self.valid_to)


class Article(models.Model):
    version = models.ForeignKey(ActVersion, on_delete=models.CASCADE, related_name="articles")
    act = models.ForeignKey(LegalAct, on_delete=models.CASCADE, related_name="articles")
    article_no = models.CharField(max_length=24)
    title = models.CharField(max_length=300, blank=True)
    text = models.TextField()
    path = models.CharField(max_length=200, blank=True)
    lang = models.CharField(max_length=5, default="uz")
    order = models.PositiveIntegerField(default=0)

    class Meta:
        ordering = ["version_id", "order", "id"]

    def __str__(self):
        return f"{self.act.short_title or self.act.title}, {self.article_no}-modda"

    @property
    def label(self) -> str:
        if self.lang == "ru":
            return f"{self.act.short_title or self.act.title}, ст. {self.article_no}"
        return f"{self.act.short_title or self.act.title}, {self.article_no}-modda"

    @property
    def url(self) -> str:
        base = self.version.source_url or self.act.source_url
        if base and "lex.uz" in base and "#" not in base:
            anchor = self.path.removeprefix("lex-anchor:")
            if self.path.startswith("lex-anchor:") and anchor.lstrip("-").isdigit():
                return f"{base}#{anchor}"
            return f"{base}#{self.article_no}"
        return base


class Chunk(models.Model):
    """Qidiruv bo'lagi: BM25 atamalari va vektor (pgvector o'rniga JSON; production da pgvector/OpenSearch)."""
    article = models.ForeignKey(Article, on_delete=models.CASCADE, related_name="chunks")
    version = models.ForeignKey(ActVersion, on_delete=models.CASCADE, related_name="chunks")
    text = models.TextField()
    terms = models.JSONField(default=dict)
    vector = models.JSONField(default=list)


class LawChange(models.Model):
    """AI-04: Lex.uz dagi yangi tahrir aniqlandi."""
    act = models.ForeignKey(LegalAct, on_delete=models.CASCADE, related_name="changes")
    old_version = models.ForeignKey(ActVersion, null=True, on_delete=models.SET_NULL, related_name="+")
    new_version = models.ForeignKey(ActVersion, on_delete=models.CASCADE, related_name="+")
    changed_articles = models.JSONField(default=list)
    summary = models.TextField(blank=True)
    detected_at = models.DateTimeField(auto_now_add=True)
    processed_at = models.DateTimeField(null=True, blank=True)
    affected = models.JSONField(default=dict)

    class Meta:
        ordering = ["-id"]


class LawSubscription(models.Model):
    """F-3.3: mavzu, akt yoki saqlangan hujjatga tegishli o'zgarish chiqsa — xabar."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="law_subscriptions")
    area = models.CharField(max_length=16, choices=AREA_CHOICES, blank=True)
    act = models.ForeignKey(LegalAct, null=True, blank=True, on_delete=models.CASCADE)
    document_id = models.BigIntegerField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
