"""E-6 advokat katalogi va verifikatsiya, E-7 bron va konsultatsiya, E-8 konsultatsiyadan keyin, E-10 shartnoma,
E-13 advokat kabineti (CRM)."""
from __future__ import annotations

from django.conf import settings
from django.db import models
from django.db.models import Q

from app.models.legal import AREA_CHOICES

ACTIVE_BOOKING = ("held", "confirmed", "accepted", "reminded")


class LegalFormation(models.Model):
    KINDS = [("byuro", "Advokatlik byurosi"), ("firma", "Advokatlik firmasi"), ("hayat", "Advokatlar hay'ati"),
             ("maslahatxona", "Yuridik maslahatxona")]
    name = models.CharField(max_length=200)
    kind = models.CharField(max_length=16, choices=KINDS, default="byuro")
    tin = models.CharField(max_length=16, blank=True)
    region = models.CharField(max_length=64, default="Toshkent")
    address = models.CharField(max_length=255, blank=True)
    merchant = models.JSONField(default=dict, blank=True)    # {"payme": "...", "click": "...", "uzum": "..."}
    admin = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                              related_name="formations_admin")
    is_demo = models.BooleanField(default=False)

    def __str__(self):
        return self.name


class ProviderProfile(models.Model):
    TYPES = [("advokat", "Advokat"), ("maslahatchi", "Yuridik maslahatchi"), ("mediator", "Mediator")]
    STATUS = [("draft", "Qoralama"), ("pending", "Tekshiruvda"), ("verified", "Tasdiqlangan"),
              ("suspended", "To'xtatilgan"), ("rejected", "Rad etilgan")]
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="provider_profile")
    formation = models.ForeignKey(LegalFormation, null=True, blank=True, on_delete=models.SET_NULL, related_name="providers")
    provider_type = models.CharField(max_length=12, choices=TYPES, default="advokat")
    license_no = models.CharField(max_length=32, blank=True)
    license_date = models.DateField(null=True, blank=True)
    certificate_no = models.CharField(max_length=32, blank=True)
    areas = models.JSONField(default=list)
    langs = models.JSONField(default=list)
    regions = models.JSONField(default=list)
    headline = models.CharField(max_length=160, blank=True)
    bio = models.TextField(blank=True)
    education = models.CharField(max_length=255, blank=True)
    experience_years = models.PositiveSmallIntegerField(default=0)
    office_address = models.CharField(max_length=255, blank=True)
    phone_public = models.CharField(max_length=20, blank=True)
    accepts_urgent = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=STATUS, default="draft", db_index=True)
    status_note = models.CharField(max_length=255, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)
    next_check_at = models.DateTimeField(null=True, blank=True)
    oferta_accepted_at = models.DateTimeField(null=True, blank=True)
    rating = models.FloatField(default=0)
    reviews_count = models.PositiveIntegerField(default=0)
    completed_count = models.PositiveIntegerField(default=0)
    response_minutes = models.PositiveIntegerField(default=60)
    lawyer_cancellations = models.PositiveIntegerField(default=0)
    avatar_color = models.CharField(max_length=9, default="#3B4BDB")
    is_demo = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return self.user.display_name

    @property
    def is_bookable(self) -> bool:
        return self.status == "verified"


class VerificationCheck(models.Model):
    """F-6.2: reestr ("Yuridik yordam", e-advokat.uz) bo'yicha tekshiruv; 30 kunda qayta."""
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="checks")
    source = models.CharField(max_length=32, default="e-advokat.uz")
    result = models.CharField(max_length=12, choices=[("active", "Faol"), ("suspended", "To'xtatilgan"),
                                                      ("not_found", "Topilmadi"), ("pending", "Kutilmoqda")])
    raw = models.JSONField(default=dict, blank=True)
    decided_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                   related_name="+")
    decision = models.CharField(max_length=12, blank=True)
    note = models.CharField(max_length=255, blank=True)
    checked_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class ServicePackage(models.Model):
    """F-7.1, SR-06: narx oldindan, paket bilan."""
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="packages")
    title = models.CharField(max_length=120)
    scope = models.TextField()
    includes = models.JSONField(default=list, blank=True)
    duration_min = models.PositiveSmallIntegerField(default=30)
    price = models.PositiveIntegerField()               # so'm
    modes = models.JSONField(default=list)              # chat | video | phone | office
    is_urgent = models.BooleanField(default=False)
    requires_agreement = models.BooleanField(default=False)   # SR-09: vakillik — shartnoma kerak
    active = models.BooleanField(default=True)

    class Meta:
        ordering = ["price"]


class Slot(models.Model):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="slots")
    start = models.DateTimeField(db_index=True)
    end = models.DateTimeField()
    mode = models.CharField(max_length=8, default="video")
    status = models.CharField(max_length=8, default="free", choices=[("free", "Bo'sh"), ("held", "Ushlab turilgan"),
                                                                    ("booked", "Band"), ("blocked", "Yopiq")])

    class Meta:
        ordering = ["start"]
        constraints = [models.UniqueConstraint(fields=["provider", "start"], name="uniq_provider_slot")]


class Promotion(models.Model):
    """F-6.5, BR-07: pullik joylashuv faqat 'Reklama' belgisi bilan, organik saralashdan alohida."""
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="promotions")
    area = models.CharField(max_length=16, choices=AREA_CHOICES)
    starts_at = models.DateTimeField()
    ends_at = models.DateTimeField()
    active = models.BooleanField(default=True)
    ethics_checked = models.BooleanField(default=False)


class ClientMatter(models.Model):
    """F-13.2 CRM va AI-14 konflikt tekshiruvi uchun advokatning ishlari (qarshi taraf faqat xesh bilan)."""
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="matters")
    title = models.CharField(max_length=200)
    client_label = models.CharField(max_length=120, blank=True)
    client_user = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    client_hash = models.CharField(max_length=64, blank=True, db_index=True)
    client_shingles = models.JSONField(default=list, blank=True)
    opposing_hash = models.CharField(max_length=64, blank=True, db_index=True)
    opposing_shingles = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=8, default="active", choices=[("active", "Faol"), ("closed", "Yopilgan")])
    notes_enc = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class CRMTask(models.Model):
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="crm_tasks")
    matter = models.ForeignKey(ClientMatter, null=True, blank=True, on_delete=models.CASCADE, related_name="tasks")
    title = models.CharField(max_length=200)
    due_at = models.DateField(null=True, blank=True)
    done = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)


class Booking(models.Model):
    STATUS = [("held", "Ushlab turilgan"), ("confirmed", "Tasdiqlangan"), ("accepted", "Qabul qilingan"),
              ("reminded", "Eslatilgan"), ("completed", "Bo'lib o'tdi"), ("finalized", "Yakunlangan"),
              ("cancelled", "Bekor"), ("no_show", "Kelmadi"), ("dispute", "Nizo")]
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="bookings")
    provider = models.ForeignKey(ProviderProfile, on_delete=models.PROTECT, related_name="bookings")
    slot = models.ForeignKey(Slot, on_delete=models.PROTECT, related_name="bookings")
    package = models.ForeignKey(ServicePackage, on_delete=models.PROTECT, related_name="bookings")
    status = models.CharField(max_length=10, choices=STATUS, default="held", db_index=True)
    mode = models.CharField(max_length=8, default="video")
    area = models.CharField(max_length=16, choices=AREA_CHOICES, default="general")
    conversation = models.ForeignKey("app.Conversation", null=True, blank=True, on_delete=models.SET_NULL)
    case = models.ForeignKey("app.Case", null=True, blank=True, on_delete=models.SET_NULL, related_name="bookings")
    price = models.PositiveIntegerField(default=0)
    cancellation_policy = models.JSONField(default=dict)
    counterparty_enc = models.TextField(blank=True)
    counterparty_hash = models.CharField(max_length=64, blank=True)
    conflict_status = models.CharField(max_length=10, default="clear", choices=[("clear", "Yo'q"),
                                                                               ("potential", "Ehtimoli bor")])
    lawyer_conflict_declared_at = models.DateTimeField(null=True, blank=True)
    hold_expires_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    lawyer_deadline_at = models.DateTimeField(null=True, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)
    reminded_24_at = models.DateTimeField(null=True, blank=True)
    reminded_1_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    finalized_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)
    cancelled_by = models.CharField(max_length=12, blank=True)
    cancel_reason = models.CharField(max_length=255, blank=True)
    meeting_url = models.CharField(max_length=255, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]
        constraints = [models.UniqueConstraint(fields=["slot"], condition=Q(status__in=ACTIVE_BOOKING),
                                               name="one_active_booking_per_slot")]   # SR-02, AC-17

    @property
    def is_active(self) -> bool:
        return self.status in ACTIVE_BOOKING

    @property
    def counterparty(self) -> str:
        from app.services.security import decrypt_text
        return decrypt_text(self.counterparty_enc)


class ConflictCheck(models.Model):
    """AI-14, BR-15: qarshi taraf nomi advokat ishlari bilan xesh va noaniq moslash orqali solishtiriladi."""
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="conflict_checks")
    client = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, on_delete=models.SET_NULL, related_name="+")
    booking = models.ForeignKey(Booking, null=True, blank=True, on_delete=models.CASCADE, related_name="conflict_checks")
    context = models.CharField(max_length=10, default="search")
    party_hash = models.CharField(max_length=64)
    result = models.CharField(max_length=10, choices=[("clear", "Yo'q"), ("potential", "Ehtimoli bor"),
                                                      ("conflict", "Konflikt")])
    matched_matter_ids = models.JSONField(default=list)
    similarity = models.FloatField(default=0)
    lawyer_decision = models.CharField(max_length=12, blank=True)
    lawyer_declared_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class IntakeBrief(models.Model):
    """AI-11, F-7.5: 1 bet — masala, faktlar, xronologiya, hujjatlar, savollar; mijoz tanlagan qism ulashiladi."""
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="brief")
    content = models.JSONField(default=dict)
    shared_file_ids = models.JSONField(default=list)
    include_brief = models.BooleanField(default=True)
    consent_id = models.BigIntegerField(null=True, blank=True)
    client_approved_at = models.DateTimeField(null=True, blank=True)
    ai_output = models.ForeignKey("app.AIOutput", null=True, blank=True, on_delete=models.SET_NULL)


class Consultation(models.Model):
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="consultation")
    started_at = models.DateTimeField(null=True, blank=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    transcript_consent = models.BooleanField(default=False)
    transcript_enc = models.TextField(blank=True)
    lawyer_notes_enc = models.TextField(blank=True)


class ChatMessage(models.Model):
    """F-7.6: chat konsultatsiya, fayl almashish bilan."""
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="messages")
    sender = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    text_enc = models.TextField(blank=True)
    document = models.ForeignKey("app.Document", null=True, blank=True, on_delete=models.SET_NULL)
    created_at = models.DateTimeField(auto_now_add=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["id"]


class ConsultationSummary(models.Model):
    """AI-15, SR-10, AC-22: advokat tasdiqlamaguncha mijozga ko'rinmaydi."""
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="summary")
    draft_enc = models.TextField(blank=True)
    final_enc = models.TextField(blank=True)
    action_plan = models.JSONField(default=list)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                    related_name="+")
    approved_at = models.DateTimeField(null=True, blank=True)
    ai_output = models.ForeignKey("app.AIOutput", null=True, blank=True, on_delete=models.SET_NULL)
    edit_ratio = models.FloatField(default=0)


class Review(models.Model):
    """F-8.3, BR-06: faqat 'Bo'lib o'tdi' dan keyin, 30 kun ichida; advokat bitta javob; pul evaziga o'chirilmaydi."""
    MOD = [("pending", "Moderatsiyada"), ("published", "E'lon qilingan"), ("rejected", "Rad etilgan")]
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="review")
    client = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    provider = models.ForeignKey(ProviderProfile, on_delete=models.CASCADE, related_name="reviews")
    score = models.PositiveSmallIntegerField()
    text = models.TextField(blank=True)
    status = models.CharField(max_length=10, choices=MOD, default="pending")
    reply = models.TextField(blank=True)
    reply_status = models.CharField(max_length=10, choices=MOD, blank=True)
    reply_at = models.DateTimeField(null=True, blank=True)
    moderated_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL,
                                     related_name="+")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]


class EngagementAgreement(models.Model):
    """F-10.1, SR-09: yuridik yordam shartnomasi; OneID yoki E-IMZO bilan qabul."""
    booking = models.OneToOneField(Booking, on_delete=models.CASCADE, related_name="agreement")
    text = models.TextField()
    status = models.CharField(max_length=10, default="sent", choices=[("sent", "Yuborildi"), ("accepted", "Qabul qilindi")])
    accepted_via = models.CharField(max_length=10, blank=True)
    accepted_at = models.DateTimeField(null=True, blank=True)


class PowerOfAttorney(models.Model):
    """F-10.2: Vakolat.uz elektron ishonchnomasi — yaratish havolasi va tekshirish."""
    booking = models.ForeignKey(Booking, on_delete=models.CASCADE, related_name="powers")
    number = models.CharField(max_length=64)
    url = models.URLField(blank=True)
    status = models.CharField(max_length=10, default="unverified", choices=[("unverified", "Tekshirilmagan"),
                                                                           ("valid", "Amalda"), ("invalid", "Yaroqsiz")])
    checked_at = models.DateTimeField(null=True, blank=True)
