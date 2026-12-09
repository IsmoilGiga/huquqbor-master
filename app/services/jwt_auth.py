"""JWT: access 15 daqiqa, refresh 30 kun; 'mfa' da'vosi — 2FA o'tilganini bildiradi (privileged endpointlar uchun)."""
from __future__ import annotations

from rest_framework_simplejwt.authentication import JWTAuthentication
from rest_framework_simplejwt.tokens import RefreshToken


def issue_tokens(user, *, mfa: bool = False) -> dict:
    refresh = RefreshToken.for_user(user)
    refresh["role"] = user.role
    refresh["mfa"] = bool(mfa)
    access = refresh.access_token
    access["role"] = user.role
    access["mfa"] = bool(mfa)
    return {"access": str(access), "refresh": str(refresh), "mfa": bool(mfa)}


class HuquqJWTAuthentication(JWTAuthentication):
    def authenticate(self, request):
        result = super().authenticate(request)
        if result is None:
            return None
        user, token = result
        if user.deleted_at is not None or not user.is_active:
            return None
        request.mfa_passed = bool(token.get("mfa", False))
        # Django request ga ham (DRF Request emas) — permission sinflari uchun
        getattr(request, "_request", request).mfa_passed = request.mfa_passed
        return user, token
