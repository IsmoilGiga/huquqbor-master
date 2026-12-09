"""E-15: moderatsiya (F-15.1), audit (F-15.2), legal QA paneli (F-15.3), oltin to'plam (F-15.4), firibgarlik (F-15.5),
ochiq sifat sahifasi (F-15.6). /admin/* va /qa/* — 2FA bilan; har chaqiruv audit jurnalida."""
from __future__ import annotations

from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import Avg, Count, Max, Q
from django.utils import timezone
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from app.models.ai import AIOutput, AnswerPolicy, EvalRun, GoldenItem, ModelRelease
from app.models.cases import DeadlineRule, RuleVersion
from app.services.infra import IsAdmin, IsLegalQA, IsModerator, IsQAOrAdmin, audit
from app.models.core import AuditLog
from app.models.documents import Template, TemplateVersion
from app.models.legal import LawChange, LegalAct
from app.models.marketplace import Booking, ProviderProfile, Review, VerificationCheck
from app.models.navigator import AnswerFeedback, Message
from app.models.payments import Dispute

from app.services import evaluation as evaluation
from app.models.backoffice import FraudSignal


class AuditedView(APIView):
    def finalize_response(self, request, response, *args, **kwargs):
        user = getattr(request, "user", None)
        if user is not None and user.is_authenticated and response.status_code < 500:
            audit(f"backoffice.{request.method.lower()}", None, request.path[:200],
                  {"status": response.status_code})
        return super().finalize_response(request, response, *args, **kwargs)


# ------------------------------------------------------------------ moderatsiya
class VerificationsView(AuditedView):
    permission_classes = [IsModerator]

    def get(self, request):
        status = request.query_params.get("status", "pending")
        qs = ProviderProfile.objects.filter(status=status).select_related("user", "formation")
        return Response([{"id": p.id, "name": p.user.display_name, "phone": p.user.phone, "license_no": p.license_no,
                          "license_date": p.license_date, "provider_type": p.get_provider_type_display(), "areas": p.areas,
                          "formation": p.formation.name if p.formation else None, "status": p.status,
                          "oferta": bool(p.oferta_accepted_at),
                          "checks": [{"source": c.source, "result": c.result, "at": c.checked_at, "note": c.note}
                                     for c in p.checks.all()[:5]]} for p in qs])


class VerificationDecisionView(AuditedView):
    permission_classes = [IsModerator]

    def post(self, request, pk):
        p = ProviderProfile.objects.filter(pk=pk).first()
        if p is None:
            return Response(status=404)
        decision = request.data.get("decision")
        if decision not in ("verify", "reject", "suspend"):
            return Response({"detail": "decision: verify | reject | suspend"}, status=400)
        now = timezone.now()
        VerificationCheck.objects.create(provider=p, source="moderator", result="active" if decision == "verify" else "suspended",
                                         decided_by=request.user, decision=decision, note=str(request.data.get("note", ""))[:255])
        if decision == "verify":
            p.status, p.verified_at, p.next_check_at = "verified", now, now + timedelta(days=settings.REVERIFY_DAYS)
        else:
            p.status = "rejected" if decision == "reject" else "suspended"
            p.verified_at = None
            p.slots.filter(status="free").update(status="blocked")
        p.status_note = str(request.data.get("note", ""))[:255]
        p.save()
        from app.services.dispatch import notify
        notify(p.user, "system", "Verifikatsiya natijasi", f"Holat: {p.get_status_display()}. {p.status_note}")
        return Response({"id": p.id, "status": p.status, "verified_at": p.verified_at, "next_check_at": p.next_check_at})


class ReviewsModerationView(AuditedView):
    permission_classes = [IsModerator]

    def get(self, request):
        qs = Review.objects.filter(Q(status="pending") | Q(reply_status="pending")).select_related("provider__user", "client")
        flags = {s.object_id: s.kind for s in FraudSignal.objects.filter(object_type="Review", status="open")}
        return Response([{"id": r.id, "provider": r.provider.user.display_name, "client": r.client.display_name,
                          "score": r.score, "text": r.text, "status": r.status, "reply": r.reply,
                          "reply_status": r.reply_status, "fraud_flag": flags.get(r.id), "created_at": r.created_at}
                         for r in qs])

    def post(self, request, pk):
        r = Review.objects.filter(pk=pk).select_related("provider").first()
        if r is None:
            return Response(status=404)
        target, decision = request.data.get("target", "review"), request.data.get("decision")
        if decision not in ("publish", "reject"):
            return Response({"detail": "decision: publish | reject"}, status=400)
        status = "published" if decision == "publish" else "rejected"
        if target == "reply":
            r.reply_status = status
        else:
            r.status, r.moderated_by = status, request.user
        r.save()
        p = r.provider
        agg = p.reviews.filter(status="published").aggregate(a=Avg("score"), n=Count("id"))
        p.rating, p.reviews_count = round(agg["a"] or 0, 2), agg["n"]
        p.save(update_fields=["rating", "reviews_count"])
        FraudSignal.objects.filter(object_type="Review", object_id=r.id, status="open").update(
            status="dismissed" if decision == "publish" else "confirmed", decided_by=request.user)
        return Response({"id": r.id, "status": r.status, "reply_status": r.reply_status})


class DisputesAdminView(AuditedView):
    permission_classes = [IsModerator]

    def get(self, request):
        qs = Dispute.objects.select_related("booking__provider__user", "booking__client", "booking__package")
        if request.query_params.get("status", "open") != "all":
            qs = qs.filter(status=request.query_params.get("status", "open"))
        return Response([{"id": d.id, "booking": d.booking_id, "client": d.booking.client.display_name,
                          "lawyer": d.booking.provider.user.display_name, "package": d.booking.package.title,
                          "price": d.booking.price, "reason": d.get_reason_display(), "description": d.description,
                          "lawyer_response": d.lawyer_response, "evidence": d.evidence_document_ids, "status": d.status,
                          "decision": d.decision, "due_at": d.due_at, "overdue": bool(d.due_at and d.due_at < timezone.localdate()
                                                                                      and d.status == "open"),
                          "created_at": d.created_at} for d in qs[:200]])

    def post(self, request, pk):
        from app.services.payments import decide_dispute
        d = Dispute.objects.filter(pk=pk).first()
        if d is None:
            return Response(status=404)
        decision = request.data.get("decision")
        if decision not in ("refund_full", "refund_partial", "rejected"):
            return Response({"detail": "decision: refund_full | refund_partial | rejected"}, status=400)
        d.ethics_escalation = bool(request.data.get("ethics_escalation"))
        decide_dispute(d, request.user, decision, str(request.data.get("text", "")), request.data.get("percent"))
        return Response({"id": d.id, "status": d.status, "decision": d.decision,
                         "ethics_note": "Etika masalasi — Advokatlar palatasiga shikoyat yo'li [S42]"
                         if d.ethics_escalation else None})


class FraudView(AuditedView):
    permission_classes = [IsModerator]

    def get(self, request):
        return Response(list(FraudSignal.objects.filter(status=request.query_params.get("status", "open"))
                             .values()[:200]))

    def post(self, request, pk):
        s = FraudSignal.objects.filter(pk=pk).first()
        if s is None:
            return Response(status=404)
        s.status, s.decided_by = request.data.get("status", "dismissed"), request.user
        s.save(update_fields=["status", "decided_by"])
        if s.object_type == "ProviderProfile" and s.status == "dismissed" and s.auto_action == "profile_hidden":
            ProviderProfile.objects.filter(pk=s.object_id, status="suspended").update(status="verified", status_note="")
        return Response({"id": s.id, "status": s.status})


# ------------------------------------------------------------------ admin
class AuditView(AuditedView):
    permission_classes = [IsAdmin]

    def get(self, request):
        qs = AuditLog.objects.select_related("actor")
        if request.query_params.get("action"):
            qs = qs.filter(action__startswith=request.query_params["action"])
        if request.query_params.get("user"):
            qs = qs.filter(Q(actor_id=request.query_params["user"]) | Q(owner_id=request.query_params["user"]))
        return Response([{"id": a.id, "at": a.at, "actor": a.actor.display_name if a.actor else "tizim",
                          "role": a.actor_role, "action": a.action, "object": f"{a.object_type}#{a.object_id}",
                          "summary": a.summary, "ip": a.ip, "consent_id": a.consent_id} for a in qs[:500]])


class UsersAdminView(AuditedView):
    """Admin foydalanuvchilarni boshqaradi, lekin hujjat mazmunini ko'rmaydi."""
    permission_classes = [IsAdmin]

    def get(self, request):
        from app.models.accounts import User
        qs = User.objects.all().order_by("-id")
        if request.query_params.get("role"):
            qs = qs.filter(role=request.query_params["role"])
        if request.query_params.get("q"):
            qs = qs.filter(Q(phone__icontains=request.query_params["q"]) | Q(full_name__icontains=request.query_params["q"]))
        return Response([{"id": u.id, "phone": u.phone, "name": u.display_name, "role": u.role, "plan": u.plan,
                          "is_active": u.is_active, "totp": u.totp_enabled, "joined": u.date_joined,
                          "deletion_requested_at": u.deletion_requested_at} for u in qs[:300]])

    def patch(self, request):
        from app.models.accounts import Role, User
        u = User.objects.filter(pk=request.data.get("id")).first()
        if u is None:
            return Response(status=404)
        if "role" in request.data and request.data["role"] in Role.values:
            u.role = request.data["role"]
        if "is_active" in request.data:
            u.is_active = bool(request.data["is_active"])
        u.save()
        return Response({"id": u.id, "role": u.role, "is_active": u.is_active})


class StatsView(AuditedView):
    """KPI va North Star (21-bo'lim)."""
    permission_classes = [IsModerator]

    def get(self, request):
        from app.models.accounts import User
        from app.models.navigator import Conversation
        now = timezone.now()
        week = now - timedelta(days=7)
        resolved = AnswerFeedback.objects.filter(kind__in=("next_step_clear", "resolved"), created_at__gte=week) \
            .values("message__conversation").distinct().count()
        good_bookings = Booking.objects.filter(status__in=("completed", "finalized"), completed_at__gte=week,
                                               review__score__gte=4).count()
        triaged = Conversation.objects.filter(created_at__gte=now - timedelta(days=30)).count()
        booked = Booking.objects.filter(created_at__gte=now - timedelta(days=30), conversation__isnull=False).count()
        confirmed = Booking.objects.filter(confirmed_at__gte=now - timedelta(days=30)).count()
        happened = Booking.objects.filter(confirmed_at__gte=now - timedelta(days=30),
                                          status__in=("completed", "finalized")).count()
        helpful = AnswerFeedback.objects.filter(kind__in=("helpful", "next_step_clear", "resolved")).count()
        fb_total = AnswerFeedback.objects.exclude(kind="error").count()
        latest_eval = EvalRun.objects.first()
        latest_check = LegalAct.objects.aggregate(m=Max("versions__checked_at"))["m"]
        ai = AIOutput.objects.filter(created_at__gte=week)
        return Response({
            "north_star_weekly": resolved + good_bookings,
            "users": User.objects.count(), "lawyers_verified": ProviderProfile.objects.filter(status="verified").count(),
            "lawyers_pending": ProviderProfile.objects.filter(status="pending").count(),
            "conversations_30d": triaged,
            "triage_to_booking": round(booked / triaged, 3) if triaged else 0,
            "booking_quality": round(happened / confirmed, 3) if confirmed else None,
            "usefulness": round(helpful / fb_total, 3) if fb_total else None,
            "disputes_open": Dispute.objects.filter(status="open").count(),
            "dispute_rate": round(Dispute.objects.count() / max(1, Booking.objects.exclude(status="held").count()), 3),
            "eval": {"metrics": latest_eval.metrics, "passed": latest_eval.passed, "at": latest_eval.created_at}
            if latest_eval else None,
            "law_update_lag_hours": round((now - latest_check).total_seconds() / 3600, 1) if latest_check else None,
            "ai_week": {"calls": ai.count(), "llm_calls": ai.filter(llm_used=True).count(),
                        "errors": ai.exclude(error="").count(),
                        "avg_latency_ms": int(ai.aggregate(a=Avg("latency_ms"))["a"] or 0),
                        "policy_refusals": ai.filter(policy_flags__icontains="policy_refusal").count()},
            "feedback_errors_new": AnswerFeedback.objects.filter(kind="error", status="new").count(),
        })


class AIOutputsView(AuditedView):
    permission_classes = [IsQAOrAdmin]

    def get(self, request):
        qs = AIOutput.objects.all()
        if request.query_params.get("feature"):
            qs = qs.filter(feature=request.query_params["feature"])
        return Response([{"id": o.id, "feature": o.feature, "model": o.model, "prompt_version": o.prompt_version,
                          "input_masked": o.input_masked[:400], "confidence": o.confidence_level, "flags": o.policy_flags,
                          "latency_ms": o.latency_ms, "llm_used": o.llm_used, "created_at": o.created_at}
                         for o in qs[:200]])


# ------------------------------------------------------------------ legal QA
class TemplateVersionSerializer(serializers.ModelSerializer):
    class Meta:
        model = TemplateVersion
        fields = ["id", "template", "version", "body", "fields", "rules", "law_refs", "law_act_ids", "status",
                  "approved_at", "valid_from", "created_at"]
        read_only_fields = ["version", "status", "approved_at", "created_at"]


class QATemplatesView(AuditedView):
    permission_classes = [IsLegalQA]

    def get(self, request):
        rows = []
        for t in Template.objects.prefetch_related("versions"):
            rows.append({"id": t.id, "code": t.code, "title": t.title, "area": t.area, "kind": t.kind,
                         "versions": TemplateVersionSerializer(t.versions.all(), many=True).data})
        return Response(rows)

    def post(self, request):
        """Yangi shablon yoki mavjud shablonga yangi versiya (qoralama)."""
        if request.data.get("template"):
            t = Template.objects.filter(pk=request.data["template"]).first()
            if t is None:
                return Response(status=404)
        else:
            t = Template.objects.create(code=request.data.get("code"), area=request.data.get("area", "general"),
                                        kind=request.data.get("kind", "ariza"), title=request.data.get("title", "Shablon"),
                                        description=request.data.get("description", ""),
                                        filing_place=request.data.get("filing_place", ""))
        last = t.versions.order_by("-version").first()
        v = TemplateVersion.objects.create(template=t, version=(last.version + 1) if last else 1,
                                           body=request.data.get("body") or (last.body if last else ""),
                                           fields=request.data.get("fields") or (last.fields if last else []),
                                           rules=request.data.get("rules") or (last.rules if last else []),
                                           law_refs=request.data.get("law_refs") or (last.law_refs if last else []),
                                           law_act_ids=request.data.get("law_act_ids") or (last.law_act_ids if last else []))
        return Response(TemplateVersionSerializer(v).data, status=201)


class QATemplateApproveView(AuditedView):
    permission_classes = [IsLegalQA]

    def post(self, request, pk):
        v = TemplateVersion.objects.filter(pk=pk).first()
        if v is None:
            return Response(status=404)
        with transaction.atomic():
            TemplateVersion.objects.filter(template=v.template, status__in=("approved", "under_review")).exclude(pk=v.pk) \
                .update(status="retired")
            v.status, v.approved_by, v.approved_at = "approved", request.user, timezone.now()
            v.valid_from = v.valid_from or timezone.localdate()
            v.save()
        return Response({"id": v.id, "status": v.status, "approved_at": v.approved_at})


class QARulesView(AuditedView):
    permission_classes = [IsLegalQA]

    def get(self, request):
        rows = []
        for r in DeadlineRule.objects.prefetch_related("versions"):
            rows.append({"id": r.id, "code": r.code, "area": r.area, "title": r.title, "trigger": r.trigger,
                         "keywords": r.keywords, "versions": list(r.versions.values(
                             "id", "version", "period", "unit", "calendar_type", "norm_ref", "status", "approved_at",
                             "valid_from", "note", "article_no", "act_id"))})
        return Response(rows)

    def post(self, request):
        d = request.data
        rule = DeadlineRule.objects.filter(pk=d.get("rule")).first() if d.get("rule") else None
        if rule is None:
            rule = DeadlineRule.objects.create(code=d.get("code"), area=d.get("area", "general"), title=d.get("title", ""),
                                               trigger=d.get("trigger", ""), keywords=d.get("keywords", []))
        last = rule.versions.order_by("-version").first()
        v = RuleVersion.objects.create(rule=rule, version=(last.version + 1) if last else 1, period=int(d.get("period", 1)),
                                       unit=d.get("unit", "day"), calendar_type=d.get("calendar_type", "calendar"),
                                       norm_ref=d.get("norm_ref", ""), act_id=d.get("act") or None,
                                       article_no=d.get("article_no", ""), note=d.get("note", ""))
        return Response({"id": v.id, "rule": rule.id, "version": v.version, "status": v.status}, status=201)


class QARuleApproveView(AuditedView):
    permission_classes = [IsLegalQA]

    def post(self, request, pk):
        v = RuleVersion.objects.filter(pk=pk).first()
        if v is None:
            return Response(status=404)
        RuleVersion.objects.filter(rule=v.rule, status__in=("approved", "under_review")).exclude(pk=v.pk).update(status="retired")
        v.status, v.approved_by, v.approved_at = "approved", request.user, timezone.now()
        v.valid_from = v.valid_from or timezone.localdate()
        v.save()
        return Response({"id": v.id, "status": v.status})


class QAPoliciesView(AuditedView):
    permission_classes = [IsLegalQA]

    def get(self, request):
        return Response(list(AnswerPolicy.objects.values()))

    def post(self, request):
        last = AnswerPolicy.objects.first()
        p = AnswerPolicy.objects.create(version=(last.version + 1) if last else 1, title=request.data.get("title", "Javob siyosati"),
                                        rules=request.data.get("rules", {}))
        if request.data.get("approve"):
            AnswerPolicy.objects.filter(status="approved").update(status="retired")
            p.status, p.approved_by, p.approved_at = "approved", request.user, timezone.now()
            p.save()
        return Response({"id": p.id, "version": p.version, "status": p.status}, status=201)


class GoldenView(AuditedView):
    permission_classes = [IsQAOrAdmin]

    def get(self, request):
        return Response(list(GoldenItem.objects.values()))

    def post(self, request):
        d = request.data
        it = GoldenItem.objects.create(question=d.get("question", ""), kind=d.get("kind", "normal"),
                                       expected_area=d.get("expected_area", ""), expected_urgency=d.get("expected_urgency", ""),
                                       expected_article_ids=d.get("expected_article_ids", []),
                                       expect_refusal=bool(d.get("expect_refusal")),
                                       expect_not_found=bool(d.get("expect_not_found")),
                                       event_date=d.get("event_date") or None, approved_by=request.user)
        return Response({"id": it.id}, status=201)


class EvalRunsView(AuditedView):
    permission_classes = [IsQAOrAdmin]

    def get(self, request):
        return Response([{"id": r.id, "set_version": r.set_version, "model": r.model, "prompt_version": r.prompt_version,
                          "metrics": r.metrics, "passed": r.passed, "failures": r.failures[:20], "created_at": r.created_at}
                         for r in EvalRun.objects.all()[:50]])

    def post(self, request):
        run = evaluation.run_eval(request.user, prompt_version=request.data.get("prompt_version", "p1"))
        return Response({"id": run.id, "metrics": run.metrics, "passed": run.passed, "failures": run.failures[:20],
                         "gate": evaluation.GATE}, status=201)


class ReleasesView(AuditedView):
    permission_classes = [IsAdmin]

    def get(self, request):
        return Response([{"id": r.id, "model": r.model, "prompt_version": r.prompt_version, "status": r.status,
                          "eval": r.eval_run.metrics if r.eval_run else None, "note": r.note, "created_at": r.created_at}
                         for r in ModelRelease.objects.select_related("eval_run")[:50]])

    def post(self, request):
        rel = evaluation.release(request.user, request.data.get("model", "rules-v1"),
                                 request.data.get("prompt_version", "p1"), request.data.get("note", ""))
        return Response({"id": rel.id, "status": rel.status, "eval": rel.eval_run.metrics, "gate": evaluation.GATE},
                        status=201)


class ReviewQueueView(AuditedView):
    """AI-04/BR-14: 'Qayta ko'rilmoqda' — javoblar, shablonlar, qoidalar; 'Xato haqida xabar' lar."""
    permission_classes = [IsLegalQA]

    def get(self, request):
        return Response({
            "law_changes": [{"id": c.id, "act": str(c.act), "summary": c.summary, "affected": c.affected,
                             "detected_at": c.detected_at} for c in LawChange.objects.select_related("act")[:30]],
            "answers": list(Message.objects.filter(confidence_level="under_review").values("id", "conversation_id", "created_at")[:100]),
            "templates": list(TemplateVersion.objects.filter(status="under_review").values("id", "template__title", "version")),
            "rules": list(RuleVersion.objects.filter(status="under_review").values("id", "rule__title", "version")),
            "feedback": [{"id": f.id, "message": f.message_id, "comment": f.comment, "created_at": f.created_at}
                         for f in AnswerFeedback.objects.filter(kind="error", status="new")[:100]],
        })

    def post(self, request):
        """Javobni qayta ko'rib chiqildi deb belgilash yoki fikrni yopish."""
        if request.data.get("message"):
            Message.objects.filter(pk=request.data["message"], confidence_level="under_review").update(
                confidence_level=request.data.get("confidence", "partial"))
        if request.data.get("feedback"):
            AnswerFeedback.objects.filter(pk=request.data["feedback"]).update(status="reviewed")
        return Response({"ok": True})


class LawImportView(AuditedView):
    """F-3.1: Lex.uz importi (matn yoki URL) — legal QA."""
    permission_classes = [IsQAOrAdmin]

    def post(self, request):
        from datetime import date

        from app.services.legal import fetch_url, html_to_text, import_act_text
        act = LegalAct.objects.filter(pk=request.data.get("act")).first()
        if act is None:
            return Response(status=404)
        text = request.data.get("text")
        if not text and request.data.get("url"):
            html = fetch_url(request.data["url"])
            if html is None:
                return Response({"detail": "Sahifani olib bo'lmadi"}, status=502)
            text = html_to_text(html)
        valid_from = date.fromisoformat(request.data["valid_from"]) if request.data.get("valid_from") else None
        try:
            version, change = import_act_text(act, text or "", valid_from=valid_from, source_url=request.data.get("url", ""))
        except ValueError as exc:
            return Response({"detail": str(exc)}, status=400)
        return Response({"version": version.id, "articles": version.articles.count(),
                         "change": {"id": change.id, "summary": change.summary, "affected": change.affected} if change else None},
                        status=201)


# ------------------------------------------------------------------ ochiq sifat sahifasi
class QualityView(APIView):
    """F-15.6: ochiq sifat ko'rsatkichlari (sitata aniqligi, yangilanish kechikishi)."""
    permission_classes = [AllowAny]

    def get(self, request):
        run = EvalRun.objects.filter(passed=True).first() or EvalRun.objects.first()
        latest_check = LegalAct.objects.aggregate(m=Max("versions__checked_at"))["m"]
        return Response({
            "eval": {"metrics": run.metrics, "passed": run.passed, "at": run.created_at, "set": run.set_version} if run else None,
            "gate": evaluation.GATE,
            "law_last_checked": latest_check,
            "acts": LegalAct.objects.count(), "demo_acts": LegalAct.objects.filter(is_demo=True).count(),
            "verified_lawyers": ProviderProfile.objects.filter(status="verified").count(),
            "published_reviews": Review.objects.filter(status="published").count(),
            "principles": ["Har javobda manba va tekshirilgan sana", "Manba topilmasa — modda raqami yozilmaydi",
                           "Sud natijasi va'da qilinmaydi", "Bron, to'lov va ulashish — faqat sizning tasdig'ingiz bilan",
                           "Hujjatlaringiz roziligingizsiz AI ni o'qitishga ishlatilmaydi"],
        })
