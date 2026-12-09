"""DRF infratuzilmasi: RFC 7807 xatolar, kursorli sahifalash, cheklovlar, idempotentlik, audit va rol ruxsatlari."""
from __future__ import annotations

import functools
import threading

from django.http import Http404
from rest_framework import exceptions, permissions, status
from rest_framework.response import Response
from rest_framework.views import exception_handler

_local = threading.local()


def current_request():
    return getattr(_local, "request", None)


def set_current_request(request):
    _local.request = request


# ------------------------------------------------------------------ RFC 7807
def problem_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None
    detail = response.data
    title = {
        400: "Noto'g'ri so'rov", 401: "Avtorizatsiya kerak", 403: "Ruxsat yo'q", 404: "Topilmadi",
        405: "Metod ruxsat etilmagan", 409: "Ziddiyat", 410: "Muddati o'tgan", 413: "Fayl juda katta",
        415: "Format qo'llab-quvvatlanmaydi", 422: "Qayta ishlab bo'lmadi", 428: "Idempotency-Key kerak",
        429: "So'rovlar juda ko'p",
    }.get(response.status_code, "Xato")
    body = {"type": "about:blank", "title": title, "status": response.status_code,
            "instance": context["request"].path if context.get("request") else ""}
    if isinstance(detail, dict) and set(detail) - {"detail", "code"}:
        body["errors"] = detail
        body["detail"] = "Maydonlarni tekshiring"
    elif isinstance(detail, dict):
        body["detail"] = str(detail.get("detail", ""))
        if "code" in detail:
            body["code"] = detail["code"]
    elif isinstance(detail, list):
        body["detail"] = "; ".join(str(d) for d in detail)
    else:
        body["detail"] = str(detail)
    extra = getattr(exc, "extra", None)
    if extra:
        body.update(extra)
    response.data = body
    response["Content-Type"] = "application/problem+json"
    return response


class Conflict(exceptions.APIException):
    status_code = status.HTTP_409_CONFLICT
    default_detail = "Ziddiyat"

    def __init__(self, detail=None, **extra):
        super().__init__(detail)
        self.extra = extra


class Gone(exceptions.APIException):
    status_code = status.HTTP_410_GONE
    default_detail = "Muddati o'tgan"


from app.services.drf import AIRate, AnonRate, CursorPage, OTPRate, UserRate


# ------------------------------------------------------------------ audit
def client_ip(request) -> str | None:
    if request is None:
        return None
    return (request.META.get("HTTP_X_FORWARDED_FOR", "").split(",")[0].strip() or request.META.get("REMOTE_ADDR")) or None


def audit(action: str, obj=None, summary: str = "", data: dict | None = None, actor=None, owner_id=None,
          consent_id=None):
    from app.models.core import AuditLog

    request = current_request()
    user = actor
    if user is None and request is not None and getattr(request, "user", None) and request.user.is_authenticated:
        user = request.user
    if owner_id is None and obj is not None:
        owner_id = getattr(obj, "owner_id", None) or getattr(obj, "client_id", None) or getattr(obj, "user_id", None)
    return AuditLog.objects.create(
        actor=user if (user is not None and getattr(user, "pk", None)) else None,
        actor_role=getattr(user, "role", "") or "",
        action=action,
        object_type=obj.__class__.__name__ if obj is not None else "",
        object_id=str(getattr(obj, "pk", "") or ""),
        owner_id=owner_id,
        consent_id=consent_id,
        summary=(summary or "")[:255],
        data=data or {},
        ip=client_ip(request),
    )


def log_access(owner, viewer, obj, purpose: str, consent_id=None, allowed=True, title: str = ""):
    """F-1.5: mijoz materialini boshqa shaxs ko'rsa — "Kim ko'rdi" ga yoziladi."""
    from app.models.core import AccessLog

    if owner is None or viewer is None or owner.pk == viewer.pk:
        return None
    return AccessLog.objects.create(owner=owner, viewer=viewer, object_type=obj.__class__.__name__,
                                    object_id=str(obj.pk), object_title=title[:255], purpose=purpose,
                                    consent_id=consent_id, allowed=allowed)


def get_owned_or_404(queryset, request, **lookup):
    """NFR-06, AC-26: begona yozuv — 404; urinish audit jurnaliga yoziladi."""
    obj = queryset.filter(**lookup).first()
    if obj is None:
        model = queryset.model
        exists = model._default_manager.filter(**{k: v for k, v in lookup.items() if k in ("pk", "id")}).first()
        if exists is not None:
            audit("access.denied", exists, "Begona yozuvga urinish",
                  {"path": request.path, "method": request.method},
                  owner_id=getattr(exists, "owner_id", None) or getattr(exists, "client_id", None))
        raise Http404
    return obj


def jsonable(obj):
    """JSONField uchun: sana/vaqt, Decimal, UUID — matnga (DjangoJSONEncoder)."""
    import json

    from django.core.serializers.json import DjangoJSONEncoder
    return json.loads(json.dumps(obj, cls=DjangoJSONEncoder, ensure_ascii=False))


# ------------------------------------------------------------------ idempotentlik
def idempotent(endpoint: str):
    """Idempotency-Key majburiy: bir xil kalit bilan takroriy so'rov oldingi javobni qaytaradi."""

    def deco(fn):
        @functools.wraps(fn)
        def wrapper(self, request, *args, **kwargs):
            from app.models.core import IdempotencyRecord

            key = request.headers.get("Idempotency-Key", "").strip()
            existing = IdempotencyRecord.objects.filter(user=request.user, key=key, endpoint=endpoint).first()
            if existing:
                resp = Response(existing.body, status=existing.status_code)
                resp["Idempotent-Replay"] = "true"
                return resp
            response = fn(self, request, *args, **kwargs)
            if 200 <= response.status_code < 300:
                IdempotencyRecord.objects.get_or_create(user=request.user, key=key, endpoint=endpoint,
                                                        defaults={"status_code": response.status_code,
                                                                  "body": jsonable(response.data)})
            return response

        @functools.wraps(fn)
        def guarded(self, request, *args, **kwargs):
            if not request.headers.get("Idempotency-Key", "").strip():
                exc = exceptions.APIException("Idempotency-Key sarlavhasi majburiy")
                exc.status_code = 428
                raise exc
            return wrapper(self, request, *args, **kwargs)

        return guarded

    return deco


# ------------------------------------------------------------------ rol ruxsatlari
class HasRole(permissions.BasePermission):
    roles: tuple[str, ...] = ()
    require_mfa = False
    message = "Bu bo'lim sizning rolingiz uchun emas"

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated and user.role in self.roles):
            return False
        if self.require_mfa and not getattr(request, "mfa_passed", False):
            self.message = "Ikki bosqichli kirish (2FA) talab qilinadi"
            return False
        return True


def role_permission(*roles: str, mfa: bool = False):
    return type(f"Role_{'_'.join(roles)}", (HasRole,), {"roles": roles, "require_mfa": mfa})


IsClientLike = role_permission("client", "business")
IsLawyer = role_permission("lawyer", mfa=True)
IsLawyerOrFormation = role_permission("lawyer", "formation_admin", mfa=True)
IsModerator = role_permission("moderator", "admin", mfa=True)
IsLegalQA = role_permission("legal_qa", mfa=True)
IsAdmin = role_permission("admin", mfa=True)
IsQAOrAdmin = role_permission("legal_qa", "admin", mfa=True)
