"""E-1 API: SMS kod, OneID, Telegram, 2FA, profil, rozilik, "Kim ko'rdi", akkauntni o'chirish."""
from __future__ import annotations

import hashlib
import hmac
import secrets
import time
from datetime import timedelta

import pyotp
from django.conf import settings
from django.core import signing
from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from app.services.infra import OTPRate, audit
from app.models.core import AccessLog, AuditLog

from app.services.jwt_auth import issue_tokens
from app.models.accounts import ConsentGrant, OTPCode, Role, User, normalize_phone

OTP_TTL = timedelta(minutes=5)


def _hash_code(phone: str, code: str) -> str:
    return hmac.new(settings.SECRET_KEY.encode(), f"{phone}:{code}".encode(), hashlib.sha256).hexdigest()


class UserSerializer(serializers.ModelSerializer):
    display_name = serializers.CharField(read_only=True)
    requires_mfa = serializers.BooleanField(read_only=True)
    provider_id = serializers.SerializerMethodField()
    org_id = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = ["id", "phone", "full_name", "display_name", "role", "language", "script", "notification_prefs",
                  "quiet_hours_start", "quiet_hours_end", "large_font", "plan", "allow_anonymized_eval",
                  "oneid_verified_at", "telegram_id", "totp_enabled", "requires_mfa", "deletion_requested_at",
                  "provider_id", "org_id", "is_demo"]
        read_only_fields = ["id", "phone", "role", "plan", "oneid_verified_at", "telegram_id", "totp_enabled",
                            "deletion_requested_at", "is_demo"]

    def get_provider_id(self, obj):
        prof = getattr(obj, "provider_profile", None)
        return prof.id if prof else None

    def get_org_id(self, obj):
        member = obj.memberships.filter(status="active").first() if hasattr(obj, "memberships") else None
        return member.org_id if member else None


def _login_payload(user: User) -> dict:
    """Privileged rol: 2FA yoqilgan bo'lsa — mfa_token; yo'q bo'lsa — mfa=False tokenlar va sozlash talabi."""
    if user.requires_mfa and user.totp_enabled:
        token = signing.dumps({"uid": user.pk, "t": int(time.time())}, salt="mfa")
        payload = {"mfa_required": True, "mfa_token": token}
        if settings.DEMO_MODE:
            # demo: hali ishlatilmagan vaqt qadami uchun kod (takroriy kirishda replay himoyasi to'sib qo'ymasin)
            step = max(int(time.time()) // 30, user.totp_last_step + 1)
            payload["dev_totp"] = pyotp.TOTP(user.totp_secret).at(step * 30)
        return payload
    data = issue_tokens(user, mfa=False)
    data["user"] = UserSerializer(user).data
    if user.requires_mfa:
        data["mfa_setup_required"] = True
    return data


class OTPRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [OTPRate]

    class In(serializers.Serializer):
        phone = serializers.CharField(max_length=20)

    def post(self, request):
        s = self.In(data=request.data)
        s.is_valid(raise_exception=True)
        phone = normalize_phone(s.validated_data["phone"])
        if len(phone) < 12:
            return Response({"detail": "Telefon raqami noto'g'ri"}, status=400)
        code = f"{secrets.randbelow(1_000_000):06d}"
        OTPCode.objects.create(phone=phone, code_hash=_hash_code(phone, code), expires_at=timezone.now() + OTP_TTL)
        from app.services.channels import send_sms
        send_sms(phone, f"HuquqBor: tasdiqlash kodi {code}. Hech kimga aytmang.")
        data = {"sent": True, "phone": phone, "expires_in": int(OTP_TTL.total_seconds())}
        if settings.DEMO_MODE:
            data["dev_code"] = code
        return Response(data)


class OTPVerifyView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [OTPRate]

    class In(serializers.Serializer):
        phone = serializers.CharField(max_length=20)
        code = serializers.CharField(max_length=6)
        full_name = serializers.CharField(max_length=150, required=False, allow_blank=True)

    def post(self, request):
        s = self.In(data=request.data)
        s.is_valid(raise_exception=True)
        phone = normalize_phone(s.validated_data["phone"])
        otp = OTPCode.objects.filter(phone=phone, used_at__isnull=True, expires_at__gt=timezone.now()).order_by("-id").first()
        if otp is None or otp.attempts >= 5:
            return Response({"detail": "Kod eskirgan. Yangi kod so'rang"}, status=400)
        if not hmac.compare_digest(otp.code_hash, _hash_code(phone, s.validated_data["code"].strip())):
            otp.attempts += 1
            otp.save(update_fields=["attempts"])
            return Response({"detail": "Kod noto'g'ri"}, status=400)
        otp.used_at = timezone.now()
        otp.save(update_fields=["used_at"])
        user, created = User.objects.get_or_create(phone=phone)
        if user.deleted_at is not None:
            return Response({"detail": "Akkaunt o'chirilgan"}, status=403)
        if created:
            user.full_name = s.validated_data.get("full_name", "")
            user.set_unusable_password()
            user.save()
            audit("auth.register", user, "Yangi foydalanuvchi", actor=user, owner_id=user.pk)
        audit("auth.login", user, "SMS kod bilan kirish", actor=user, owner_id=user.pk)
        return Response(_login_payload(user))


def _match_totp_step(user, code: str) -> int | None:
    """Kod to'g'ri va avval ishlatilmagan bo'lsa — uning vaqt qadami (qayta ishlatish bloklanadi)."""
    if not (code.isdigit() and len(code) == 6 and user.totp_secret):
        return None
    totp = pyotp.TOTP(user.totp_secret)
    now_step = int(time.time()) // 30
    for step in (now_step - 1, now_step, now_step + 1):
        if step > user.totp_last_step and hmac.compare_digest(totp.at(step * 30), code):
            return step
    return None


class MFAVerifyView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [OTPRate]

    def post(self, request):
        try:
            data = signing.loads(request.data.get("mfa_token", ""), salt="mfa", max_age=300)
        except signing.BadSignature:
            return Response({"detail": "Seans eskirgan, qayta kiring"}, status=400)
        user = User.objects.get(pk=data["uid"])
        step = _match_totp_step(user, str(request.data.get("code", "")).strip())
        if step is None:
            audit("auth.mfa_failed", user, "2FA kodi noto'g'ri", actor=user, owner_id=user.pk)
            return Response({"detail": "2FA kodi noto'g'ri"}, status=400)
        user.totp_last_step = step
        user.save(update_fields=["totp_last_step"])
        audit("auth.mfa_ok", user, "2FA o'tildi", actor=user, owner_id=user.pk)
        out = issue_tokens(user, mfa=True)
        out["user"] = UserSerializer(user).data
        return Response(out)


class MFASetupView(APIView):
    def post(self, request):
        user = request.user
        if user.totp_enabled:
            return Response({"detail": "2FA allaqachon yoqilgan"}, status=400)
        user.totp_secret = pyotp.random_base32()
        user.save(update_fields=["totp_secret"])
        uri = pyotp.TOTP(user.totp_secret).provisioning_uri(name=user.phone, issuer_name="HuquqBor")
        data = {"secret": user.totp_secret, "otpauth_uri": uri}
        if settings.DEMO_MODE:
            data["dev_totp"] = pyotp.TOTP(user.totp_secret).now()
        return Response(data)


class MFAEnableView(APIView):
    def post(self, request):
        user = request.user
        if not user.totp_secret or not pyotp.TOTP(user.totp_secret).verify(str(request.data.get("code", "")), valid_window=1):
            return Response({"detail": "Kod noto'g'ri"}, status=400)
        user.totp_enabled = True
        user.save(update_fields=["totp_enabled"])
        audit("auth.mfa_enabled", user, "2FA yoqildi", owner_id=user.pk)
        out = issue_tokens(user, mfa=True)
        out["user"] = UserSerializer(user).data
        return Response(out)


class OneIDStartView(APIView):
    """F-1.2: OneID (OAuth 2.0). Sandbox rejimida HuquqBor ichidagi sinov sahifasiga yo'naltiradi."""
    permission_classes = [AllowAny]

    def get(self, request):
        state = signing.dumps({"n": secrets.token_hex(8)}, salt="oneid")
        if settings.ONEID_CLIENT_ID:
            url = (f"{settings.ONEID_URL}?response_type=one_code&client_id={settings.ONEID_CLIENT_ID}"
                   f"&redirect_uri={settings.PUBLIC_URL}/oneid/callback&scope=myportal&state={state}")
        else:
            url = f"/oneid/sandbox?state={state}"
        return Response({"url": url, "sandbox": not settings.ONEID_CLIENT_ID, "state": state})


class OneIDCallbackView(APIView):
    permission_classes = [AllowAny]

    def post(self, request):
        from app.services.oneid import exchange_code
        try:
            signing.loads(request.data.get("state", ""), salt="oneid", max_age=600)
        except signing.BadSignature:
            return Response({"detail": "OneID holati noto'g'ri"}, status=400)
        info = exchange_code(request.data.get("code", ""))
        if not info:
            return Response({"detail": "OneID javobi olinmadi"}, status=400)
        with transaction.atomic():
            user = User.objects.filter(oneid_sub=info["sub"]).first()
            if user is None and request.user.is_authenticated:
                user = request.user
            if user is None:
                user, _ = User.objects.get_or_create(phone=normalize_phone(info.get("phone") or f"998{info['sub'][-9:]}"))
            user.oneid_sub = info["sub"]
            user.oneid_verified_at = timezone.now()
            if not user.full_name:
                user.full_name = info.get("full_name", "")
            user.save()
        audit("auth.oneid", user, "OneID orqali identifikatsiya", actor=user, owner_id=user.pk)
        return Response(_login_payload(user))


class TelegramLoginView(APIView):
    """Telegram Login Widget ma'lumotini bot tokeni bilan tekshiradi."""
    permission_classes = [AllowAny]

    def post(self, request):
        data = {k: str(v) for k, v in request.data.items() if k != "hash"}
        received = str(request.data.get("hash", ""))
        token = settings.TELEGRAM_BOT_TOKEN
        if not token:
            return Response({"detail": "Telegram ulanmagan (TELEGRAM_BOT_TOKEN)"}, status=400)
        check = "\n".join(f"{k}={data[k]}" for k in sorted(data))
        secret = hashlib.sha256(token.encode()).digest()
        if not hmac.compare_digest(hmac.new(secret, check.encode(), hashlib.sha256).hexdigest(), received):
            return Response({"detail": "Telegram imzosi noto'g'ri"}, status=400)
        if time.time() - int(data.get("auth_date", 0)) > 86400:
            return Response({"detail": "Telegram ma'lumoti eskirgan"}, status=400)
        tg_id = int(data["id"])
        user = User.objects.filter(telegram_id=tg_id).first()
        if user is None:
            user = User.objects.create_user(phone=f"tg{tg_id}", telegram_id=tg_id,
                                            full_name=" ".join(filter(None, [data.get("first_name"), data.get("last_name")])))
        audit("auth.telegram", user, "Telegram orqali kirish", actor=user, owner_id=user.pk)
        return Response(_login_payload(user))


class ProfileView(APIView):
    def get(self, request):
        return Response(UserSerializer(request.user).data)

    def put(self, request):
        s = UserSerializer(request.user, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        audit("profile.update", request.user, "Profil sozlamalari", {"fields": sorted(request.data.keys())})
        return Response(s.data)

    patch = put


class ConsentSerializer(serializers.ModelSerializer):
    grantee_name = serializers.CharField(source="grantee.display_name", read_only=True)
    owner_name = serializers.CharField(source="owner.display_name", read_only=True)
    is_active = serializers.BooleanField(read_only=True)
    days = serializers.IntegerField(write_only=True, required=False, min_value=1, max_value=365)

    class Meta:
        model = ConsentGrant
        fields = ["id", "owner", "owner_name", "grantee", "grantee_name", "purpose", "file_ids", "include_brief",
                  "booking_id", "expires_at", "revoked_at", "created_at", "is_active", "days"]
        read_only_fields = ["owner", "expires_at", "revoked_at", "created_at"]

    def validate_file_ids(self, value):
        from app.models.documents import Document
        owner = self.context["request"].user
        ids = [int(v) for v in value]
        own = set(Document.objects.filter(owner=owner, id__in=ids, deleted_at__isnull=True).values_list("id", flat=True))
        if set(ids) - own:
            raise serializers.ValidationError("Faqat o'z hujjatlaringizni ulasha olasiz")
        return ids


class ConsentListCreate(APIView):
    def get(self, request):
        given = ConsentGrant.objects.filter(owner=request.user).select_related("grantee", "owner")[:200]
        received = ConsentGrant.objects.filter(grantee=request.user, revoked_at__isnull=True,
                                               expires_at__gt=timezone.now()).select_related("owner", "grantee")[:200]
        return Response({"given": ConsentSerializer(given, many=True).data,
                         "received": ConsentSerializer(received, many=True).data})

    def post(self, request):
        s = ConsentSerializer(data=request.data, context={"request": request})
        s.is_valid(raise_exception=True)
        days = s.validated_data.pop("days", 30)
        consent = s.save(owner=request.user, expires_at=timezone.now() + timedelta(days=days))
        audit("consent.grant", consent, f"Rozilik: {consent.purpose}", {"files": consent.file_ids,
              "brief": consent.include_brief, "grantee": consent.grantee_id}, owner_id=request.user.pk,
              consent_id=consent.pk)
        return Response(ConsentSerializer(consent).data, status=201)


class ConsentRevoke(APIView):
    def delete(self, request, pk):
        consent = ConsentGrant.objects.filter(owner=request.user, pk=pk).first()
        if consent is None:
            return Response(status=404)
        if consent.revoked_at is None:
            consent.revoked_at = timezone.now()
            consent.save(update_fields=["revoked_at"])
            audit("consent.revoke", consent, "Rozilik bekor qilindi", owner_id=request.user.pk, consent_id=consent.pk)
        return Response(status=204)


class AccessLogView(APIView):
    """F-1.5 'Kim ko'rdi'."""

    def get(self, request):
        rows = AccessLog.objects.filter(owner=request.user).select_related("viewer")[:300]
        return Response([{"id": r.id, "viewer": r.viewer.display_name if r.viewer else "—",
                          "viewer_role": r.viewer.get_role_display() if r.viewer else "", "object_type": r.object_type,
                          "object_id": r.object_id, "object_title": r.object_title, "purpose": r.purpose,
                          "allowed": r.allowed, "at": r.at} for r in rows])


class MyAuditView(APIView):
    def get(self, request):
        from django.db.models import Q
        rows = AuditLog.objects.filter(Q(owner_id=request.user.pk) | Q(actor=request.user))[:300]
        return Response([{"id": r.id, "action": r.action, "summary": r.summary, "object_type": r.object_type,
                          "object_id": r.object_id, "actor_role": r.actor_role, "at": r.at} for r in rows])


class AccountDeleteView(APIView):
    """AC-30: 30 kundan keyin ma'lumot o'chiriladi; audit yozuvlari qoladi."""

    def post(self, request):
        user = request.user
        user.deletion_requested_at = timezone.now()
        user.save(update_fields=["deletion_requested_at"])
        audit("account.delete_requested", user, "Akkauntni o'chirish so'rovi", owner_id=user.pk)
        from app.services.dispatch import notify
        due = (user.deletion_requested_at + timedelta(days=settings.ACCOUNT_DELETE_DAYS)).date()
        notify(user, "system", "Akkauntni o'chirish so'rovi qabul qilindi",
               f"Ma'lumotlaringiz {due:%d.%m.%Y} gacha o'chiriladi. Fikringiz o'zgarsa, sozlamalardan bekor qiling.")
        return Response({"scheduled_for": due})

    def delete(self, request):
        user = request.user
        user.deletion_requested_at = None
        user.save(update_fields=["deletion_requested_at"])
        audit("account.delete_cancelled", user, "O'chirish bekor qilindi", owner_id=user.pk)
        return Response(status=204)


class DataExportView(APIView):
    """Qo'shimcha: foydalanuvchi o'z ma'lumotlarini JSON ko'rinishida yuklab oladi (shaxsiy ma'lumot huquqi)."""

    def get(self, request):
        from app.models.cases import Case
        from app.models.documents import Document
        from app.models.navigator import Conversation
        u = request.user
        return Response({
            "profile": UserSerializer(u).data,
            "conversations": list(Conversation.objects.filter(user=u).values("id", "title", "area", "urgency", "created_at")),
            "documents": list(Document.objects.filter(owner=u, deleted_at__isnull=True).values("id", "title", "kind", "created_at")),
            "cases": list(Case.objects.filter(owner=u).values("id", "title", "status", "created_at")),
            "consents": ConsentSerializer(ConsentGrant.objects.filter(owner=u), many=True).data,
        })


def demo_accounts() -> list[dict]:
    rows = User.objects.filter(is_demo=True).order_by("id").values("phone", "full_name", "role")
    return [dict(r, role_label=Role(r["role"]).label) for r in rows]


class DemoAccountsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        if not settings.DEMO_MODE:
            return Response([], status=status.HTTP_200_OK)
        return Response(demo_accounts())
