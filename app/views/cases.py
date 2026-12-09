"""E-9 API: ish kartasi, vazifalar, voqealar va dalillar (AI-10), muddat kalkulyatori (AI-16), sud majlislari, kalendar."""
from __future__ import annotations

from datetime import date, datetime, timedelta

from django.db.models import Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from app.services import ai_gateway as gateway
from app.services.calendar import add_period
from app.services.infra import audit

from app.models.cases import Case, CaseEvent, CaseTask, Deadline, DeadlineRule, Hearing


def calculate(rule_code: str | None, area: str | None, start: date, *, text: str = "") -> dict:
    """AI-16: deterministik qoida dvigateli. Qoida topilmasa — sana yozilmaydi, U2 taklifi (AC-28, RM-3)."""
    rule = DeadlineRule.objects.filter(code=rule_code).first() if rule_code else None
    if rule is None and text:
        from app.services.text import normalize
        norm = normalize(text)
        for r in DeadlineRule.objects.filter(**({"area": area} if area else {})):
            if any(k in norm for k in r.keywords):
                rule = r
                break
    version = rule.current if rule else None
    if version is None:
        out = {"found": False, "due_at": None, "urgency_suggestion": "U2",
               "message": "Bu holat uchun tasdiqlangan muddat qoidasi topilmadi. Muddatni advokat bilan aniqlang."}
        gateway.record("AI-16", input_text=f"{rule_code} {area} {start}", output=out)
        return out
    due = add_period(start, version.period, version.unit, version.calendar_type)
    out = {"found": True, "rule": rule.code, "rule_title": rule.title, "rule_version": version.version,
           "rule_version_id": version.id, "trigger": rule.trigger, "start_date": start.isoformat(),
           "due_at": due.isoformat(), "period": version.period, "unit": version.get_unit_display(),
           "norm_ref": version.norm_ref, "estimated": True,
           "message": "Taxminiy oxirgi kun — advokat tasdiqlaydi. Eslatmalar: 7, 3, 1 kun va 2 soat oldin.",
           "approved_by": version.approved_by.display_name if version.approved_by else None,
           "days_left": (due - timezone.localdate()).days}
    gateway.record("AI-16", input_text=f"{rule.code} {start}", output=out)
    return out


class RulesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        rows = []
        for r in DeadlineRule.objects.prefetch_related("versions"):
            v = r.current
            if v:
                rows.append({"code": r.code, "area": r.area, "title": r.title, "trigger": r.trigger,
                             "period": v.period, "unit": v.get_unit_display(), "norm_ref": v.norm_ref,
                             "version": v.version})
        return Response(rows)


class CalculateView(APIView):
    """POST /deadlines/calculate/ (navigator) va /cases/{id}/deadlines/calculate/ (ish kartasi)."""
    permission_classes = [AllowAny]

    def post(self, request, pk=None):
        try:
            start = date.fromisoformat(str(request.data.get("start_date")))
        except ValueError:
            return Response({"detail": "Boshlanish sanasini kiriting (YYYY-MM-DD)"}, status=400)
        res = calculate(request.data.get("rule"), request.data.get("area"), start, text=str(request.data.get("text", "")))
        if res["found"] and request.data.get("save") and request.user.is_authenticated:
            case = Case.objects.filter(pk=pk, owner=request.user).first() if pk else None
            dl = Deadline.objects.create(owner=request.user, case=case, rule_version_id=res["rule_version_id"],
                                         title=res["rule_title"], start_date=start, due_at=date.fromisoformat(res["due_at"]),
                                         source="rule", estimated=True, note=f"Taxminiy · {res['norm_ref']}")
            res["deadline_id"] = dl.id
            audit("deadline.add", dl, f"Muddat kalendarga: {dl.title}")
        return Response(res)


class CaseSerializer(serializers.ModelSerializer):
    lawyer_name = serializers.SerializerMethodField()
    my_sud_url = serializers.CharField(read_only=True)
    counts = serializers.SerializerMethodField()

    class Meta:
        model = Case
        fields = ["id", "title", "area", "status", "description", "court_case_no", "court_name", "lawyer",
                  "lawyer_name", "lawyer_status_note", "conversation", "org", "created_at", "updated_at", "my_sud_url",
                  "counts"]
        read_only_fields = ["lawyer", "created_at", "updated_at"]

    def get_lawyer_name(self, obj):
        return obj.lawyer.user.display_name if obj.lawyer else None

    def get_counts(self, obj):
        return {"tasks_open": obj.tasks.filter(done=False).count(), "documents": obj.documents.filter(deleted_at__isnull=True).count(),
                "deadlines": obj.deadlines.filter(done=False).count()}


def _cases_for(user):
    return Case.objects.filter(Q(owner=user) | Q(lawyer__user=user) |
                               Q(org__members__user=user, org__members__status="active")).distinct()


class CasesView(APIView):
    def get(self, request):
        return Response(CaseSerializer(_cases_for(request.user)[:200], many=True).data)

    def post(self, request):
        s = CaseSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        case = s.save(owner=request.user)
        CaseEvent.objects.create(case=case, kind="status", title="Ish kartasi yaratildi", at=timezone.localdate())
        audit("case.create", case, f"Ish kartasi: {case.title}")
        return Response(CaseSerializer(case).data, status=201)


class CaseDetailView(APIView):
    def _case(self, request, pk):
        case = _cases_for(request.user).filter(pk=pk).first()
        if case is None:
            audit("access.denied", None, "Begona ish kartasi", {"id": pk})
        return case

    def get(self, request, pk):
        case = self._case(request, pk)
        if case is None:
            return Response(status=404)
        data = CaseSerializer(case).data
        data["tasks"] = list(case.tasks.values("id", "title", "due_at", "assignee", "done", "source"))
        data["events"] = list(case.events.values("id", "kind", "title", "details", "at", "source", "is_evidence",
                                                 "document_id"))
        data["deadlines"] = list(case.deadlines.values("id", "title", "due_at", "estimated", "note", "done", "source"))
        data["hearings"] = [{"id": h.id, "at": h.at, "court": h.court, "room": h.room, "note": h.note} for h in case.hearings.all()]
        data["documents"] = list(case.documents.filter(deleted_at__isnull=True).values("id", "title", "kind", "created_at"))
        data["bookings"] = [{"id": b.id, "status": b.get_status_display(), "start": b.slot.start,
                             "lawyer": b.provider.user.display_name} for b in case.bookings.select_related("slot", "provider__user")]
        data["is_owner"] = case.owner_id == request.user.id
        return Response(data)

    def patch(self, request, pk):
        case = self._case(request, pk)
        if case is None:
            return Response(status=404)
        allowed = {"title", "status", "description", "court_case_no", "court_name"}
        if case.lawyer and case.lawyer.user_id == request.user.id:
            allowed = {"status", "lawyer_status_note", "court_case_no", "court_name"}
        old_status = case.status
        for k in allowed & set(request.data):
            setattr(case, k, request.data[k])
        case.save()
        if case.status != old_status:
            CaseEvent.objects.create(case=case, kind="status", title=f"Holat: {case.get_status_display()}",
                                     at=timezone.localdate())
        audit("case.update", case, "Ish kartasi yangilandi", {"fields": sorted(allowed & set(request.data))},
              owner_id=case.owner_id)
        return Response(CaseSerializer(case).data)


class CaseTasksView(CaseDetailView):
    def get(self, request, pk):
        case = self._case(request, pk)
        return Response(list(case.tasks.values())) if case else Response(status=404)

    def post(self, request, pk):
        case = self._case(request, pk)
        if case is None:
            return Response(status=404)
        t = CaseTask.objects.create(case=case, title=str(request.data.get("title", ""))[:200],
                                    due_at=request.data.get("due_at") or None,
                                    assignee=request.data.get("assignee", "client"))
        return Response({"id": t.id}, status=201)

    def patch(self, request, pk):
        case = self._case(request, pk)
        t = CaseTask.objects.filter(case=case, pk=request.data.get("id")).first() if case else None
        if t is None:
            return Response(status=404)
        t.done = bool(request.data.get("done", True))
        t.save(update_fields=["done"])
        return Response({"id": t.id, "done": t.done})


class CaseEventsView(CaseDetailView):
    def get(self, request, pk):
        case = self._case(request, pk)
        return Response(list(case.events.values())) if case else Response(status=404)

    def post(self, request, pk):
        case = self._case(request, pk)
        if case is None:
            return Response(status=404)
        try:
            at = date.fromisoformat(str(request.data.get("at") or timezone.localdate()))
        except ValueError:
            return Response({"detail": "Sana noto'g'ri"}, status=400)
        e = CaseEvent.objects.create(case=case, kind=request.data.get("kind", "fact"), at=at,
                                     title=str(request.data.get("title", ""))[:255], details=str(request.data.get("details", "")),
                                     is_evidence=bool(request.data.get("is_evidence")),
                                     document_id=request.data.get("document") or None)
        return Response({"id": e.id}, status=201)


class TimelineView(CaseDetailView):
    """AI-10: xronologiya va dalillar ro'yxati; yetishmayotgan faktlar savol sifatida (natija bashorati yo'q)."""

    def get(self, request, pk):
        case = self._case(request, pk)
        if case is None:
            return Response(status=404)
        events = list(case.events.order_by("at"))
        evidence = [e for e in events if e.is_evidence or e.document_id]
        gaps = []
        kinds = {e.kind for e in events}
        if not evidence:
            gaps.append("Qaysi hujjatlar faktlarni tasdiqlaydi (shartnoma, buyruq, to'lov izi)?")
        if "hearing" not in kinds and case.status == "court":
            gaps.append("Sud majlisi sanasi kiritilmagan.")
        if case.area == "labor" and not any("buyruq" in e.title.lower() for e in events):
            gaps.append("Ishdan bo'shatish buyrug'i sanasi qachon?")
        if not case.deadlines.exists():
            gaps.append("Muddatni hisoblash uchun boshlang'ich sana kerak.")
        gateway.record("AI-10", user=request.user, input_text=f"[case {case.id}]", output={"events": len(events)})
        return Response({"timeline": [{"at": e.at, "title": e.title, "kind": e.kind, "evidence": e.is_evidence or bool(e.document_id)}
                                      for e in events],
                         "evidence": [{"title": e.title, "document": e.document_id} for e in evidence],
                         "questions": gaps, "note": "Natija bashorat qilinmaydi."})


class HearingView(CaseDetailView):
    """AC-29: ish raqami va majlis sanasi → kalendar, my.sud.uz havolasi, 7/3/1 kun eslatmalari."""

    def post(self, request, pk):
        case = self._case(request, pk)
        if case is None:
            return Response(status=404)
        try:
            at = datetime.fromisoformat(str(request.data.get("at")))
        except ValueError:
            return Response({"detail": "Majlis vaqti noto'g'ri (YYYY-MM-DDTHH:MM)"}, status=400)
        if timezone.is_naive(at):
            at = timezone.make_aware(at)
        if request.data.get("court_case_no"):
            case.court_case_no = str(request.data["court_case_no"])[:64]
        case.status = "court"
        case.save()
        local = timezone.localtime(at)
        dl = Deadline.objects.create(owner=case.owner, case=case, title=f"Sud majlisi · {case.court_case_no or case.title}",
                                     due_at=local.date(), due_time=local.time(), source="hearing", estimated=False)
        h = Hearing.objects.create(case=case, at=at, court=str(request.data.get("court", ""))[:200],
                                   room=str(request.data.get("room", ""))[:32], deadline=dl)
        CaseEvent.objects.create(case=case, kind="hearing", title=f"Sud majlisi {local:%d.%m.%Y %H:%M}", at=local.date())
        audit("case.hearing", h, "Sud majlisi kiritildi", owner_id=case.owner_id)
        return Response({"id": h.id, "deadline_id": dl.id, "my_sud_url": case.my_sud_url,
                         "reminders": ["7 kun", "3 kun", "1 kun", "2 soat"]}, status=201)


class CalendarView(APIView):
    """GET /calendar/ — barcha muddat va majlislar (mijoz va advokat)."""

    def get(self, request):
        frm = timezone.localdate() - timedelta(days=int(request.query_params.get("past_days", 7)))
        to = frm + timedelta(days=int(request.query_params.get("days", 120)))
        items = []
        for d in Deadline.objects.filter(Q(owner=request.user) | Q(case__lawyer__user=request.user), due_at__gte=frm,
                                         due_at__lte=to).select_related("case").distinct():
            items.append({"id": f"d{d.id}", "type": d.source, "title": d.title, "date": d.due_at,
                          "time": d.due_time, "estimated": d.estimated, "note": d.note, "case_id": d.case_id,
                          "done": d.done, "days_left": (d.due_at - timezone.localdate()).days})
        from app.models.marketplace import Booking
        for b in Booking.objects.filter(Q(client=request.user) | Q(provider__user=request.user),
                                        status__in=("confirmed", "accepted", "reminded"),
                                        slot__start__date__gte=frm).select_related("slot", "provider__user", "package"):
            local = timezone.localtime(b.slot.start)
            items.append({"id": f"b{b.id}", "type": "booking", "title": f"Konsultatsiya · {b.provider.user.display_name}",
                          "date": local.date(), "time": local.time(), "estimated": False, "booking_id": b.id,
                          "days_left": (local.date() - timezone.localdate()).days})
        items.sort(key=lambda x: (x["date"], str(x.get("time") or "")))
        return Response(items)


class DeadlineDoneView(APIView):
    def patch(self, request, pk):
        d = Deadline.objects.filter(pk=pk, owner=request.user).first()
        if d is None:
            return Response(status=404)
        d.done = bool(request.data.get("done", True))
        d.save(update_fields=["done"])
        return Response({"id": d.id, "done": d.done})
