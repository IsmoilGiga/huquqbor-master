"""E-1: foydalanuvchi, rollar, SMS kod, 2FA va granular rozilik."""
from __future__ import annotations

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models
from django.utils import timezone


class Role(models.TextChoices):
    CLIENT = "client", "Mijoz"
    BUSINESS = "business", "Biznes"
    LAWYER = "lawyer", "Advokat"
    FORMATION_ADMIN = "formation_admin", "Advokatlik tuzilmasi admini"
    MODERATOR = "moderator", "Moderator"
    LEGAL_QA = "legal_qa", "Legal QA"
    ADMIN = "admin", "Admin"
    PARTNER = "partner", "Hamkor NNT / klinika"


class UserManager(BaseUserManager):
    use_in_migrations = True

    def create_user(self, phone, password=None, **extra):
        if not phone:
            raise ValueError("Telefon raqami kerak")
        user = self.model(phone=normalize_phone(phone), **extra)
        if password:
            user.set_password(password)
        else:
            user.set_unusable_password()
        user.save(using=self._db)
        return user

    def create_superuser(self, phone, password=None, **extra):
        extra.update(is_staff=True, is_superuser=True, role=Role.ADMIN)
        return self.create_user(phone, password, **extra)


def normalize_phone(phone: str) -> str:
    digits = "".join(ch for ch in str(phone) if ch.isdigit())
    if len(digits) == 9:
        digits = "998" + digits
    return "+" + digits


class User(AbstractBaseUser, PermissionsMixin):
    phone = models.CharField(max_length=20, unique=True)
    full_name = models.CharField(max_length=150, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CLIENT, db_index=True)
    language = models.CharField(max_length=5, default="uz", choices=[("uz", "O'zbek"), ("ru", "Русский")])
    script = models.CharField(max_length=4, default="latn", choices=[("latn", "Lotin"), ("cyrl", "Кирилл")])
    oneid_sub = models.CharField(max_length=64, blank=True, db_index=True)
    oneid_verified_at = models.DateTimeField(null=True, blank=True)
    telegram_id = models.BigIntegerField(null=True, blank=True, unique=True)
    notification_prefs = models.JSONField(default=dict, blank=True)   # {"channels": ["telegram","sms","inapp"], ...}
    quiet_hours_start = models.PositiveSmallIntegerField(null=True, blank=True)   # 22
    quiet_hours_end = models.PositiveSmallIntegerField(null=True, blank=True)     # 8
    large_font = models.BooleanField(default=False)
    plan = models.CharField(max_length=24, default="free")
    allow_anonymized_eval = models.BooleanField(default=False)   # BR-12: alohida rozilik
    totp_secret = models.CharField(max_length=64, blank=True)
    totp_enabled = models.BooleanField(default=False)
    totp_last_step = models.BigIntegerField(default=0)
    deletion_requested_at = models.DateTimeField(null=True, blank=True)
    deleted_at = models.DateTimeField(null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    date_joined = models.DateTimeField(default=timezone.now)

    objects = UserManager()
    USERNAME_FIELD = "phone"
    REQUIRED_FIELDS: list[str] = []

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return f"{self.full_name or self.phone} ({self.role})"

    @property
    def requires_mfa(self) -> bool:
        from django.conf import settings
        return self.role in settings.PRIVILEGED_ROLES

    @property
    def display_name(self) -> str:
        return self.full_name or f"Foydalanuvchi {self.phone[-4:]}"


class OTPCode(models.Model):
    phone = models.CharField(max_length=20, db_index=True)
    code_hash = models.CharField(max_length=64)
    expires_at = models.DateTimeField()
    attempts = models.PositiveSmallIntegerField(default=0)
    used_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)


class ConsentGrant(models.Model):
    """F-1.4, BR-08: kimga, qaysi fayl, qancha muddat; bekor qilish darhol kuchga kiradi (NFR-17)."""

    PURPOSES = [("intake", "Intake brief va hujjatlar (bron)"), ("report", "Tahlil hisobotini advokatga yuborish"),
                ("dispute", "Nizo ko'rib chiqish (moderator)"), ("transcript", "Konsultatsiya transkripti"),
                ("probono", "Pro bono hamkorga uzatish")]
    owner = models.ForeignKey(User, on_delete=models.CASCADE, related_name="consents_given")
    grantee = models.ForeignKey(User, on_delete=models.CASCADE, related_name="consents_received")
    purpose = models.CharField(max_length=16, choices=PURPOSES)
    file_ids = models.JSONField(default=list, blank=True)
    include_brief = models.BooleanField(default=False)
    booking_id = models.BigIntegerField(null=True, blank=True)
    expires_at = models.DateTimeField()
    revoked_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-id"]

    @property
    def is_active(self) -> bool:
        return self.revoked_at is None and self.expires_at > timezone.now()

    def covers_file(self, file_id: int) -> bool:
        return self.is_active and int(file_id) in {int(x) for x in self.file_ids}


def active_consent(owner_id: int, grantee_id: int, *, file_id: int | None = None, brief: bool = False,
                   booking_id: int | None = None, purposes=("intake", "report", "dispute", "probono")):
    qs = ConsentGrant.objects.filter(owner_id=owner_id, grantee_id=grantee_id, revoked_at__isnull=True,
                                     expires_at__gt=timezone.now(), purpose__in=purposes)
    if booking_id is not None:
        qs = qs.filter(booking_id=booking_id)
    for consent in qs:
        if file_id is not None and consent.covers_file(file_id):
            return consent
        if brief and consent.include_brief:
            return consent
    return None
