"""E-13 advokat kabineti (MVP/2): so'rovlar, jadval, paketlar, CRM, ko-pilot, to'lovlar, xulosa, sharh javobi.
Hammasi ikki bosqichli kirish (2FA) bilan (17-bo'lim: /lawyer/* — 2FA, har chaqiruv audit)."""
from __future__ import annotations

from base64 import b64encode
from app.services.portraits import portrait_path, save_portrait
from datetime import datetime, time, timedelta

from django.db.models import Count, Sum
from django.utils import timezone
from rest_framework import serializers
from rest_framework.response import Response
from rest_framework.views import APIView

from app.services.infra import IsLawyer, IsLawyerOrFormation, audit
from app.services.security import decrypt_text, encrypt_text, party_hash, party_shingles

from app.services import marketplace as services
from app.views.marketplace import booking_dict, package_dict
from app.services.brief import copilot, draft_summary
from app.models.marketplace import Booking, ChatMessage, ClientMatter, ConsultationSummary, CRMTask, Promotion, ProviderProfile, Review, ServicePackage, Slot


class LawyerBase(APIView):
    permission_classes = [IsLawyer]

    def profile(self, request) -> ProviderProfile:
        prof = getattr(request.user, "provider_profile", None)
        if prof is None:
            prof = ProviderProfile.objects.create(user=request.user)
        return prof

    def finalize_response(self, request, response, *args, **kwargs):
        if request.method != "GET" and getattr(request, "user", None) and request.user.is_authenticated \
                and response.status_code < 400:
            audit(f"lawyer.{request.method.lower()}", None, request.path[:200], owner_id=request.user.pk)
        return super().finalize_response(request, response, *args, **kwargs)


class DashboardView(LawyerBase):
    def get(self, request):
        p = self.profile(request)
        now = timezone.now()
        bookings = Booking.objects.filter(provider=p)
        return Response({
            "profile": {"id": p.id, "status": p.status, "status_label": p.get_status_display(),
                        "verified_at": p.verified_at, "next_check_at": p.next_check_at, "rating": p.rating,
                        "reviews_count": p.reviews_count, "response_minutes": p.response_minutes,
                        "oferta_accepted": bool(p.oferta_accepted_at)},
            "pending_requests": bookings.filter(status="confirmed").count(),
            "upcoming": [booking_dict(b, request.user) for b in bookings.filter(
                status__in=("accepted", "reminded"), slot__start__gte=now).select_related("slot", "package", "client")
                .order_by("slot__start")[:5]],
            "summaries_to_approve": ConsultationSummary.objects.filter(booking__provider=p, approved_at__isnull=True).count(),
            "completed_30d": bookings.filter(status__in=("completed", "finalized"), completed_at__gte=now - timedelta(days=30)).count(),
            "revenue_30d": bookings.filter(status__in=("completed", "finalized"), completed_at__gte=now - timedelta(days=30))
            .aggregate(s=Sum("price"))["s"] or 0,
            "free_slots_7d": Slot.objects.filter(provider=p, status="free", start__gte=now, start__lte=now + timedelta(days=7)).count(),
        })


class RequestsView(LawyerBase):
    def get(self, request):
        p = self.profile(request)
        status = request.query_params.get("status")
        qs = Booking.objects.filter(provider=p).select_related("slot", "package", "client")
        qs = qs.filter(status=status) if status else qs.exclude(status__in=("held",))
        return Response([booking_dict(b, request.user) for b in qs[:200]])


class RequestDecisionView(LawyerBase):
    def post(self, request, pk, decision):
        p = self.profile(request)
        b = Booking.objects.select_related("slot", "package", "client", "provider__user").filter(pk=pk, provider=p).first()
        if b is None:
            return Response(status=404)
        if decision == "accept":
            services.accept(b, request.user, no_conflict=bool(request.data.get("no_conflict")))
            return Response(booking_dict(b, request.user))
        if decision == "decline":
            res = services.cancel(b, request.user, str(request.data.get("reason", "Advokat rad etdi")))
            b.refresh_from_db()
            return Response({**booking_dict(b, request.user), **res})
        return Response(status=404)


class PortraitView(LawyerBase):
    def post(self, request):
        p = self.profile(request)
        try:
            save_portrait(p, request.FILES.get("photo"), request.data)
        except ValueError:
            return Response({"detail": "Rasmni yuklab bo‘lmadi. JPG, PNG yoki WebP faylini tanlang."}, status=400)
        return Response(ProfileSerializer(p).data)

    def delete(self, request):
        p = self.profile(request)
        portrait_path(p).unlink(missing_ok=True)
        return Response(ProfileSerializer(p).data)


class ProfileSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()
    is_demo = serializers.BooleanField(read_only=True)

    def get_photo_url(self, obj):
        # The authenticated owner can preview a photo before profile approval.
        try:
            return "data:image/jpeg;base64," + b64encode(portrait_path(obj).read_bytes()).decode("ascii")
        except FileNotFoundError:
            return None

    class Meta:
        model = ProviderProfile
        fields = ["id", "photo_url", "is_demo", "provider_type", "license_no", "license_date", "certificate_no", "areas", "langs", "regions",
                  "headline", "bio", "education", "experience_years", "office_address", "phone_public",
                  "accepts_urgent", "status", "status_note", "verified_at", "next_check_at", "oferta_accepted_at",
                  "formation"]
        read_only_fields = ["status", "status_note", "verified_at", "next_check_at", "oferta_accepted_at"]


class ProfileView(LawyerBase):
    def get(self, request):
        return Response(ProfileSerializer(self.profile(request)).data)

    def put(self, request):
        p = self.profile(request)
        s = ProfileSerializer(p, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)


class SubmitVerificationView(LawyerBase):
    """Oqim G: litsenziya ma'lumoti → reestrdan tekshiruv (moderator) → 'Tasdiqlangan' belgisi."""

    def post(self, request):
        from app.models.marketplace import VerificationCheck
        from app.services.registry import lookup
        p = self.profile(request)
        if not p.license_no or not p.areas:
            return Response({"detail": "Litsenziya raqami va ixtisoslikni to'ldiring"}, status=400)
        if not p.oferta_accepted_at:
            return Response({"detail": "Avval oferta va etika qoidalarini qabul qiling"}, status=400)
        found = lookup(p.license_no, p.user.full_name)
        VerificationCheck.objects.create(provider=p, source=found["source"], result=found["result"], raw=found)
        p.status = "pending"
        p.save(update_fields=["status"])
        return Response({"status": p.status, "registry": found})


class OfertaView(LawyerBase):
    def post(self, request):
        p = self.profile(request)
        p.oferta_accepted_at = timezone.now()
        p.save(update_fields=["oferta_accepted_at"])
        return Response({"oferta_accepted_at": p.oferta_accepted_at})


class PackagesView(LawyerBase):
    class In(serializers.ModelSerializer):
        class Meta:
            model = ServicePackage
            fields = ["title", "scope", "includes", "duration_min", "price", "modes", "is_urgent", "requires_agreement",
                      "active"]

    def get(self, request):
        return Response([package_dict(x) | {"active": x.active} for x in self.profile(request).packages.all()])

    def post(self, request):
        s = self.In(data=request.data)
        s.is_valid(raise_exception=True)
        pk = s.save(provider=self.profile(request))
        return Response(package_dict(pk), status=201)

    def put(self, request, pk=None):
        obj = ServicePackage.objects.filter(provider=self.profile(request), pk=pk).first()
        if obj is None:
            return Response(status=404)
        s = self.In(obj, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(package_dict(obj) | {"active": obj.active})

    def delete(self, request, pk=None):
        ServicePackage.objects.filter(provider=self.profile(request), pk=pk).update(active=False)
        return Response(status=204)


class ScheduleView(LawyerBase):
    """PUT /lawyer/schedule/ — haftalik jadval: {"days": {"0": [["09:00","13:00"]], ...}, "slot_minutes": 30,
    "mode": "video", "weeks": 2} → slotlar yaratiladi (band slotlar o'zgarmaydi)."""

    def get(self, request):
        p = self.profile(request)
        now = timezone.now()
        rows = Slot.objects.filter(provider=p, start__gte=now - timedelta(hours=1), start__lte=now + timedelta(days=21))
        return Response([{"id": s.id, "start": s.start, "end": s.end, "mode": s.mode, "status": s.status} for s in rows])

    def put(self, request):
        p = self.profile(request)
        days = request.data.get("days", {})
        minutes = int(request.data.get("slot_minutes", 30))
        mode = request.data.get("mode", "video")
        weeks = min(int(request.data.get("weeks", 2)), 6)
        tz = timezone.get_current_timezone()
        created = 0
        today = timezone.localdate()
        for offset in range(weeks * 7):
            day = today + timedelta(days=offset)
            for start_s, end_s in days.get(str(day.weekday()), []):
                cur = datetime.combine(day, time.fromisoformat(start_s), tzinfo=tz)
                end = datetime.combine(day, time.fromisoformat(end_s), tzinfo=tz)
                while cur + timedelta(minutes=minutes) <= end:
                    if cur > timezone.now():
                        _, made = Slot.objects.get_or_create(provider=p, start=cur, defaults={
                            "end": cur + timedelta(minutes=minutes), "mode": mode})
                        created += int(made)
                    cur += timedelta(minutes=minutes)
        return Response({"created": created})


class SlotView(LawyerBase):
    def post(self, request, pk, action):
        s = Slot.objects.filter(provider=self.profile(request), pk=pk).first()
        if s is None or s.status in ("held", "booked"):
            return Response({"detail": "Band slotni o'zgartirib bo'lmaydi"}, status=409)
        s.status = "blocked" if action == "block" else "free"
        s.save(update_fields=["status"])
        return Response({"id": s.id, "status": s.status})


class ClientsView(LawyerBase):
    """F-13.2 CRM: ishlar va vazifalar; qarshi taraf faqat xesh bilan saqlanadi (konflikt tekshiruvi uchun)."""

    def get(self, request):
        p = self.profile(request)
        rows = []
        for m in ClientMatter.objects.filter(provider=p).prefetch_related("tasks"):
            rows.append({"id": m.id, "title": m.title, "client_label": m.client_label, "status": m.status,
                         "notes": decrypt_text(m.notes_enc), "created_at": m.created_at,
                         "tasks": [{"id": t.id, "title": t.title, "due_at": t.due_at, "done": t.done} for t in m.tasks.all()]})
        return Response(rows)

    def post(self, request):
        p = self.profile(request)
        client_label = str(request.data.get("client_label", "")).strip()
        opposing = str(request.data.get("opposing_party", "")).strip()
        m = ClientMatter.objects.create(
            provider=p, title=str(request.data.get("title", "Ish"))[:200], client_label=client_label[:120],
            client_hash=party_hash(client_label) if client_label else "",
            client_shingles=party_shingles(client_label) if client_label else [],
            opposing_hash=party_hash(opposing) if opposing else "",
            opposing_shingles=party_shingles(opposing) if opposing else [],
            notes_enc=encrypt_text(str(request.data.get("notes", ""))))
        return Response({"id": m.id}, status=201)


class CRMTaskView(LawyerBase):
    def post(self, request):
        p = self.profile(request)
        matter = ClientMatter.objects.filter(provider=p, pk=request.data.get("matter")).first()
        t = CRMTask.objects.create(provider=p, matter=matter, title=str(request.data.get("title", ""))[:200],
                                   due_at=request.data.get("due_at") or None)
        return Response({"id": t.id}, status=201)

    def patch(self, request, pk):
        t = CRMTask.objects.filter(provider=self.profile(request), pk=pk).first()
        if t is None:
            return Response(status=404)
        t.done = bool(request.data.get("done", True))
        t.save(update_fields=["done"])
        return Response({"id": t.id, "done": t.done})


class CopilotView(LawyerBase):
    def post(self, request):
        task = request.data.get("task", "draft")
        if task not in ("draft", "search", "check"):
            return Response({"detail": "task: draft | search | check"}, status=400)
        return Response(copilot(task, str(request.data.get("text", ""))[:8000], user=request.user))


class SummaryDraftView(LawyerBase):
    """AI-15 qoralama; advokat tahrirlaydi va tasdiqlaydi."""

    def post(self, request, pk):
        p = self.profile(request)
        b = Booking.objects.filter(pk=pk, provider=p, status__in=("completed", "finalized")).first()
        if b is None:
            return Response({"detail": "Konsultatsiya 'Bo'lib o'tdi' holatida emas"}, status=409)
        cons = getattr(b, "consultation", None)
        notes = str(request.data.get("notes", ""))
        if cons is not None and notes:
            cons.lawyer_notes_enc = encrypt_text(notes)
            cons.save(update_fields=["lawyer_notes_enc"])
        chat = [decrypt_text(m.text_enc) for m in ChatMessage.objects.filter(booking=b)]
        transcript = decrypt_text(cons.transcript_enc) if cons and cons.transcript_consent else ""
        res = draft_summary(chat=chat, lawyer_notes=notes or (decrypt_text(cons.lawyer_notes_enc) if cons else ""),
                            transcript=transcript, area=b.area, user=request.user)
        s, _ = ConsultationSummary.objects.update_or_create(booking=b, defaults={
            "draft_enc": encrypt_text(res["text"]), "action_plan": res["plan"], "ai_output_id": res["ai_output_id"],
            "approved_at": None, "approved_by": None})
        return Response({"draft": res["text"], "action_plan": res["plan"], "visible_to_client": False})


class SummaryApproveView(LawyerBase):
    """POST /consultations/{id}/summary/approve/ — AC-22; vazifalar ish kartasiga."""

    def post(self, request, pk):
        import difflib
        p = self.profile(request)
        b = Booking.objects.filter(pk=pk, provider=p).select_related("client").first()
        s = getattr(b, "summary", None) if b else None
        if s is None:
            return Response(status=404)
        final = str(request.data.get("text") or decrypt_text(s.draft_enc))
        plan = request.data.get("action_plan") or s.action_plan
        draft = decrypt_text(s.draft_enc)
        s.edit_ratio = round(1 - difflib.SequenceMatcher(None, draft, final).ratio(), 3)
        s.final_enc, s.action_plan = encrypt_text(final), plan
        s.approved_by, s.approved_at = request.user, timezone.now()
        s.save()
        b.status, b.finalized_at = "finalized", timezone.now()
        b.save(update_fields=["status", "finalized_at"])
        from app.models.cases import Case, CaseTask
        case = b.case
        if case is None:
            case = Case.objects.create(owner=b.client, lawyer=p, title=f"{b.package.title} — {p.user.display_name}",
                                       area=b.area, status="in_progress")
            b.case = case
            b.save(update_fields=["case"])
        for item in plan:
            CaseTask.objects.create(case=case, title=str(item.get("title", ""))[:200], source="summary")
        from app.services.dispatch import notify
        notify(b.client, "booking", "Advokat xulosani tasdiqladi", "Reja va vazifalar ish kartangizda.",
               related=("Booking", b.id))
        audit("summary.approve", s, "Xulosa tasdiqlandi", {"edit_ratio": s.edit_ratio}, owner_id=b.client_id)
        return Response({"approved_at": s.approved_at, "case_id": case.id, "edit_ratio": s.edit_ratio})


class ReviewReplyView(LawyerBase):
    """AC-24: bitta javob, moderatsiyadan keyin sharh ostida."""

    def post(self, request, pk):
        r = Review.objects.filter(pk=pk, provider=self.profile(request), status="published").first()
        if r is None:
            return Response(status=404)
        if r.reply:
            return Response({"detail": "Har bir sharhga faqat bitta javob"}, status=409)
        r.reply, r.reply_status, r.reply_at = str(request.data.get("text", ""))[:1500], "pending", timezone.now()
        r.save(update_fields=["reply", "reply_status", "reply_at"])
        return Response({"id": r.id, "reply_status": r.reply_status})


class ReviewsView(LawyerBase):
    def get(self, request):
        rows = Review.objects.filter(provider=self.profile(request))
        return Response([{"id": r.id, "score": r.score, "text": r.text, "status": r.status, "reply": r.reply,
                          "reply_status": r.reply_status, "created_at": r.created_at} for r in rows])


class PaymentsReportView(APIView):
    """F-13.4: advokat va byuro admini uchun to'lovlar va hisobot."""
    permission_classes = [IsLawyerOrFormation]

    def get(self, request):
        from app.models.payments import Payment
        if request.user.role == "formation_admin":
            qs = Payment.objects.filter(booking__provider__formation__admin=request.user)
        else:
            qs = Payment.objects.filter(booking__provider__user=request.user)
        rows = qs.select_related("booking__package", "booking__provider__user").order_by("-id")[:300]
        totals = qs.values("status").annotate(n=Count("id"), s=Sum("amount"))
        return Response({"totals": list(totals), "items": [
            {"id": p.id, "booking": p.booking_id, "amount": p.amount, "status": p.status, "provider": p.provider,
             "merchant_id": p.merchant_id, "lawyer": p.booking.provider.user.display_name if p.booking else "",
             "package": p.booking.package.title if p.booking else "", "created_at": p.created_at, "paid_at": p.paid_at}
            for p in rows]})


class PromotionsView(LawyerBase):
    def get(self, request):
        return Response(list(Promotion.objects.filter(provider=self.profile(request)).values()))

    def post(self, request):
        p = self.profile(request)
        if p.status != "verified":
            return Response({"detail": "Faqat tasdiqlangan profil"}, status=400)
        start = timezone.now()
        promo = Promotion.objects.create(provider=p, area=request.data.get("area", (p.areas or ["general"])[0]),
                                         starts_at=start, ends_at=start + timedelta(days=int(request.data.get("days", 30))),
                                         ethics_checked=False)
        return Response({"id": promo.id, "note": "Etika tekshiruvidan keyin 'Reklama' belgisi bilan ko'rinadi (OQ-04)"},
                        status=201)


class FormationView(APIView):
    """Advokatlik tuzilmasi admini: byuro advokatlari, umumiy jadval; mijoz materiallari faqat rozilik bilan."""
    permission_classes = [IsLawyerOrFormation]

    def get(self, request):
        from app.models.marketplace import LegalFormation
        f = LegalFormation.objects.filter(admin=request.user).first() if request.user.role == "formation_admin" \
            else getattr(getattr(request.user, "provider_profile", None), "formation", None)
        if f is None:
            return Response({"detail": "Tuzilma topilmadi"}, status=404)
        lawyers = ProviderProfile.objects.filter(formation=f).select_related("user")
        now = timezone.now()
        return Response({"id": f.id, "name": f.name, "kind": f.get_kind_display(), "merchant": list(f.merchant.keys()),
                         "lawyers": [{"id": p.id, "name": p.user.display_name, "status": p.status,
                                      "upcoming": Booking.objects.filter(provider=p, status__in=("accepted", "reminded"),
                                                                         slot__start__gte=now).count(),
                                      "free_slots": Slot.objects.filter(provider=p, status="free", start__gte=now).count()}
                                     for p in lawyers]})
