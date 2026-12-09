"""E-3 API: vaqtga bog'liq qidiruv, tahrirlar tarixi, qonun o'zgarishi obunasi."""
from __future__ import annotations

from datetime import date

from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from app.services.infra import audit

from app.models.legal import AREA_CHOICES, ActVersion, Article, LawChange, LawSubscription, LegalAct
from app.services.legal_search import search


class SearchView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        q = request.query_params.get("q", "").strip()
        if not q:
            return Response({"results": []})
        on_date = None
        if request.query_params.get("date"):
            try:
                on_date = date.fromisoformat(request.query_params["date"])
            except ValueError:
                return Response({"detail": "Sana YYYY-MM-DD formatida bo'lsin"}, status=400)
        hits = search(q, on_date=on_date, lang=request.query_params.get("lang") or None,
                      area=request.query_params.get("area") or None, k=int(request.query_params.get("k", 10)))
        return Response({"query": q, "date": on_date, "results": [h.as_dict() for h in hits]})


class ActSerializer(serializers.ModelSerializer):
    versions_count = serializers.IntegerField(source="versions.count", read_only=True)

    class Meta:
        model = LegalAct
        fields = ["id", "act_no", "kind", "title", "short_title", "lang", "area", "source_url", "is_demo",
                  "is_official", "versions_count"]


class ActsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        qs = LegalAct.objects.all()
        if request.query_params.get("area"):
            qs = qs.filter(area=request.query_params["area"])
        return Response({"areas": [{"code": c, "label": lbl} for c, lbl in AREA_CHOICES],
                         "results": ActSerializer(qs, many=True).data})


class ActVersionsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        act = LegalAct.objects.filter(pk=pk).first()
        if act is None:
            return Response(status=404)
        rows = []
        for v in ActVersion.objects.filter(act=act).order_by("-valid_from"):
            rows.append({"id": v.id, "label": v.label, "valid_from": v.valid_from, "valid_to": v.valid_to,
                         "status": v.status, "checked_at": v.checked_at, "source_url": v.source_url,
                         "articles": [{"id": a.id, "article_no": a.article_no, "title": a.title, "text": a.text}
                                      for a in v.articles.all()]})
        return Response({"act": ActSerializer(act).data, "versions": rows})


class ArticleView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        a = Article.objects.select_related("version", "act").filter(pk=pk).first()
        if a is None:
            return Response(status=404)
        return Response({"id": a.id, "label": a.label, "title": a.title, "text": a.text, "url": a.url,
                         "valid_from": a.version.valid_from, "valid_to": a.version.valid_to,
                         "checked_at": a.version.checked_at, "is_demo": a.act.is_demo, "act_id": a.act_id})


class SubscriptionSerializer(serializers.ModelSerializer):
    act_title = serializers.CharField(source="act.title", read_only=True, default="")

    class Meta:
        model = LawSubscription
        fields = ["id", "area", "act", "act_title", "document_id", "created_at"]


class LawSubscriptionsView(APIView):
    def get(self, request):
        return Response(SubscriptionSerializer(LawSubscription.objects.filter(user=request.user), many=True).data)

    def post(self, request):
        s = SubscriptionSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        if not (s.validated_data.get("area") or s.validated_data.get("act") or s.validated_data.get("document_id")):
            return Response({"detail": "Mavzu, akt yoki hujjatni tanlang"}, status=400)
        sub = s.save(user=request.user)
        audit("law.subscribe", sub, "Qonun o'zgarishi obunasi")
        return Response(SubscriptionSerializer(sub).data, status=201)


class LawSubscriptionDelete(APIView):
    def delete(self, request, pk):
        LawSubscription.objects.filter(user=request.user, pk=pk).delete()
        return Response(status=204)


class LawChangesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        rows = LawChange.objects.select_related("act", "new_version")[:50]
        return Response([{"id": c.id, "act": str(c.act), "act_id": c.act_id, "summary": c.summary,
                          "changed_articles": c.changed_articles, "valid_from": c.new_version.valid_from,
                          "detected_at": c.detected_at, "affected": c.affected} for c in rows])
