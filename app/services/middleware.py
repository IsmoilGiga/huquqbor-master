from __future__ import annotations

from app.services.infra import set_current_request


class RequestContextMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        set_current_request(request)
        try:
            return self.get_response(request)
        finally:
            set_current_request(None)


class SecurityHeadersMiddleware:
    """CSP va boshqa xavfsizlik sarlavhalari (SPA uchun mos)."""

    CSP = ("default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
           "script-src 'self'; font-src 'self' data:; connect-src 'self'; frame-src https://meet.jit.si; "
           "frame-ancestors 'none'; base-uri 'self'; form-action 'self'")

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        response = self.get_response(request)
        if not request.path.startswith("/api/docs"):
            response.setdefault("Content-Security-Policy", self.CSP)
        response.setdefault("Permissions-Policy", "camera=(self), microphone=(self), geolocation=()")
        response.setdefault("X-Content-Type-Options", "nosniff")
        return response
