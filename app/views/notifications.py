from __future__ import annotations

from django.utils import timezone
from rest_framework.response import Response
from rest_framework.views import APIView

from app.models.notifications import Notification


class NotificationsView(APIView):
    def get(self, request):
        qs = Notification.objects.filter(user=request.user).exclude(status="deferred")[:100]
        return Response({"unread": Notification.objects.filter(user=request.user, read_at__isnull=True)
                         .exclude(status="deferred").count(),
                         "results": [{"id": n.id, "kind": n.kind, "title": n.title, "body": n.body, "data": n.data,
                                      "related_type": n.related_type, "related_id": n.related_id, "critical": n.critical,
                                      "delivered_via": n.delivered_via, "created_at": n.created_at, "read": bool(n.read_at)}
                                     for n in qs]})

    def post(self, request):
        ids = request.data.get("ids")
        qs = Notification.objects.filter(user=request.user, read_at__isnull=True)
        if ids:
            qs = qs.filter(id__in=ids)
        return Response({"marked": qs.update(read_at=timezone.now())})
