from __future__ import annotations

from django.conf import settings
from django.db import connection
from django.http import FileResponse, Http404, JsonResponse
from django.utils import timezone


def health(request):
    ok = True
    try:
        with connection.cursor() as cur:
            cur.execute("SELECT 1")
    except Exception:
        ok = False
    return JsonResponse({"status": "ok" if ok else "degraded", "time": timezone.now().isoformat(),
                         "demo": settings.DEMO_MODE}, status=200 if ok else 503)


def spa(request, *args, **kwargs):
    """React ilovasi: barcha /api dan tashqari yo'llar index.html ga."""
    index = settings.FRONTEND_DIST / "index.html"
    if not index.is_file():
        raise Http404("Frontend build topilmadi (templates/dist/index.html). templates papkasida: npm run build")
    response = FileResponse(index.open("rb"), content_type="text/html; charset=utf-8")
    response["Cache-Control"] = "no-cache"
    return response
