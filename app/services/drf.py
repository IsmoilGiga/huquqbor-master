"""DRF sozlamalari uchun sinflar (alohida modul — aylanma importning oldini oladi)."""
from rest_framework.pagination import CursorPagination
from rest_framework.throttling import AnonRateThrottle, UserRateThrottle


class CursorPage(CursorPagination):
    ordering = "-id"
    page_size_query_param = "page_size"
    max_page_size = 100


class UserRate(UserRateThrottle):
    scope = "user"


class AnonRate(AnonRateThrottle):
    scope = "anon"


class AIRate(UserRateThrottle):
    scope = "ai"


class OTPRate(AnonRateThrottle):
    scope = "otp"
