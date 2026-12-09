"""E-6 / E-7 / E-8 / E-10 mijoz tomoni API."""
from __future__ import annotations

import re
from datetime import timedelta

from django.conf import settings
from django.http import FileResponse, Http404, HttpResponseNotAllowed
from app.services.portraits import portrait_path, portrait_url
from django.db.models import Q
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from app.models.accounts import ConsentGrant, active_consent
from app.services.infra import audit, idempotent, log_access
from app.services.security import decrypt_text, encrypt_text

from app.services import marketplace as services
from app.services.brief import build_brief
from app.models.marketplace import ACTIVE_BOOKING, Booking, ChatMessage, IntakeBrief, PowerOfAttorney, ProviderProfile, Review, ServicePackage, Slot


def provider_card(p: ProviderProfile, extra: dict | None = None) -> dict:
    data = {"id": p.id, "name": p.user.display_name, "headline": p.headline, "provider_type": p.provider_type,
            "provider_type_label": p.get_provider_type_display(), "areas": p.areas, "langs": p.langs,
            "regions": p.regions, "experience_years": p.experience_years, "rating": round(p.rating, 1),
            "reviews_count": p.reviews_count, "response_minutes": p.response_minutes, "verified": p.status == "verified",
            "verified_at": p.verified_at, "formation": p.formation.name if p.formation else None,
            "accepts_urgent": p.accepts_urgent, "avatar_color": p.avatar_color, "photo_url": portrait_url(p), "is_demo": p.is_demo,
            "license_no": p.license_no}
    if extra:
        data.update(extra)
    return data


def package_dict(pk: ServicePackage) -> dict:
    return {"id": pk.id, "title": pk.title, "scope": pk.scope, "includes": pk.includes, "duration_min": pk.duration_min,
            "price": pk.price, "currency": "UZS", "modes": pk.modes, "is_urgent": pk.is_urgent,
            "requires_agreement": pk.requires_agreement}


def provider_portrait(request, pk):
    if request.method not in ("GET", "HEAD"):
        return HttpResponseNotAllowed(["GET", "HEAD"])
    profile = ProviderProfile.objects.filter(pk=pk, status="verified").first()
    if not profile:
        raise Http404
    try:
        response = FileResponse(portrait_path(profile).open("rb"), content_type="image/jpeg")
    except FileNotFoundError:
        raise Http404
    response["Cache-Control"] = "no-cache"
    response["X-Content-Type-Options"] = "nosniff"
    return response


class ProvidersView(APIView):
    """GET /providers/?area=&lang=&region=&price_max=&available=&urgent=&q=&counterparty="""
    permission_classes = [AllowAny]

    def get(self, request):
        qp = request.query_params
        res = services.rank_providers(area=qp.get("area") or None, lang=qp.get("lang") or None,
                                      region=qp.get("region") or None, price_max=qp.get("price_max") or None,
                                      available=qp.get("available") in ("1", "true"), urgent=qp.get("urgent") in ("1", "true"),
                                      q=qp.get("q") or None, counterparty=qp.get("counterparty") or None,
                                      client=request.user if request.user.is_authenticated else None)

        def card(r, ad=False):
            return provider_card(r["provider"], {"score": r["score"], "reasons": r["reasons"], "min_price": r["min_price"],
                                                 "next_slot": r["next_slot"], "is_ad": ad,
                                                 "ad_label": "Reklama" if ad else ""})
        return Response({"results": [card(r) for r in res["results"]], "ads": [card(r, True) for r in res["ads"]],
                         "ranking_criteria": res["ranking_criteria"],
                         "price_guide": services.price_guide(qp.get("area") or None)})


class ProviderDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        p = ProviderProfile.objects.select_related("user", "formation").filter(pk=pk, status="verified").first()
        if p is None:
            return Response(status=404)   # AC-16: tasdiqlanmagan profil ko'rinmaydi
        reviews = p.reviews.filter(status="published").select_related("client")[:30]
        return Response(provider_card(p, {
            "bio": p.bio, "education": p.education, "office_address": p.office_address,
            "license_date": p.license_date, "next_check_at": p.next_check_at,
            "packages": [package_dict(x) for x in p.packages.filter(active=True)],
            "reviews": [{"id": r.id, "score": r.score, "text": r.text, "created_at": r.created_at,
                         "client": r.client.display_name.split(" ")[0],
                         "reply": r.reply if r.reply_status == "published" else ""} for r in reviews],
            "cancellation_policy": services.cancellation_policy()}))


class ProviderSlotsView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        services.expire_holds()
        start = timezone.now() + timedelta(minutes=30)
        rows = Slot.objects.filter(provider_id=pk, provider__status="verified", status="free", start__gt=start,
                                   start__lt=start + timedelta(days=14))
        return Response([{"id": s.id, "start": s.start, "end": s.end, "mode": s.mode} for s in rows])


class ProviderPackagesView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        return Response([package_dict(x) for x in ServicePackage.objects.filter(provider_id=pk, active=True,
                                                                                 provider__status="verified")])


class PriceGuideView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(services.price_guide(request.query_params.get("area")))


def booking_dict(b: Booking, viewer) -> dict:
    is_lawyer = viewer.id == b.provider.user_id
    data = {
        "id": b.id, "status": b.status, "status_label": b.get_status_display(), "mode": b.mode, "area": b.area,
        "price": b.price, "currency": "UZS", "slot": {"id": b.slot_id, "start": b.slot.start, "end": b.slot.end},
        "package": package_dict(b.package), "provider": provider_card(b.provider),
        "client": {"id": b.client_id, "name": b.client.display_name} if is_lawyer else None,
        "hold_expires_at": b.hold_expires_at, "confirmed_at": b.confirmed_at, "accepted_at": b.accepted_at,
        "lawyer_deadline_at": b.lawyer_deadline_at, "completed_at": b.completed_at, "cancelled_at": b.cancelled_at,
        "cancelled_by": b.cancelled_by, "cancel_reason": b.cancel_reason, "cancellation_policy": b.cancellation_policy,
        "meeting_url": b.meeting_url if b.status in ("accepted", "reminded", "completed") else "",
        "conversation_id": b.conversation_id, "case_id": b.case_id,
        "conflict_check_required": is_lawyer and b.conflict_status == "potential" and not b.lawyer_conflict_declared_at,
        "has_brief": hasattr(b, "brief"), "has_summary": hasattr(b, "summary"),
        "summary_approved": bool(getattr(getattr(b, "summary", None), "approved_at", None)),
        "can_review": _can_review(b) and viewer.id == b.client_id,
        "review": ({"score": b.review.score, "text": b.review.text, "status": b.review.status,
                    "reply": b.review.reply, "reply_status": b.review.reply_status} if hasattr(b, "review") else None),
        "agreement": ({"status": b.agreement.status, "accepted_at": b.agreement.accepted_at}
                      if hasattr(b, "agreement") else None),
        "payment": _payment_info(b),
    }
    if is_lawyer:
        # SR-05: qarshi taraf nomi advokatga faqat bron qabul qilingandan keyin ochiladi
        data["counterparty"] = b.counterparty if b.status in ("accepted", "reminded", "completed", "finalized") else None
    else:
        data["counterparty"] = b.counterparty
    return data


def _payment_info(b: Booking):
    p = b.payments.order_by("-id").first() if hasattr(b, "payments") else None
    return {"id": p.id, "status": p.status, "amount": p.amount, "checkout_url": p.checkout_url, "provider": p.provider} if p else None


def _can_review(b: Booking) -> bool:
    if b.status not in ("completed", "finalized") or hasattr(b, "review") or not b.completed_at:
        return False
    return timezone.now() - b.completed_at <= timedelta(days=settings.REVIEW_WINDOW_DAYS)


def _booking_for(request, pk) -> Booking:
    b = Booking.objects.select_related("slot", "package", "provider__user", "client").filter(pk=pk).filter(
        Q(client=request.user) | Q(provider__user=request.user)).first()
    if b is None:
        if request.user.role in ("moderator", "admin"):
            b = Booking.objects.filter(pk=pk).first()
        if b is None:
            audit("access.denied", None, "Begona bron", {"id": pk})
            from django.http import Http404
            raise Http404
    return b


class BookingsView(APIView):
    def get(self, request):
        qs = Booking.objects.filter(client=request.user).select_related("slot", "package", "provider__user")
        if request.query_params.get("active"):
            qs = qs.filter(status__in=ACTIVE_BOOKING)
        return Response([booking_dict(b, request.user) for b in qs[:100]])

    @idempotent("bookings.create")
    def post(self, request):
        """Slot 10 daqiqa ushlanadi; javobda tasdiq ekrani uchun narx, paket, bekor qilish qoidasi (AC-19)."""
        d = request.data
        booking = services.create_hold(client=request.user, slot_id=int(d.get("slot", 0)),
                                       package_id=int(d.get("package", 0)), counterparty=str(d.get("counterparty", "")),
                                       area=d.get("area", "general"), conversation=d.get("conversation_id"),
                                       mode=d.get("mode"))
        return Response(booking_dict(booking, request.user), status=201)


class BookingDetailView(APIView):
    def get(self, request, pk):
        return Response(booking_dict(_booking_for(request, pk), request.user))


class BookingActionView(APIView):
    def post(self, request, pk, action):
        b = _booking_for(request, pk)
        if action == "confirm":
            pay = services.confirm(b, request.user)
            b.refresh_from_db()
            return Response({**booking_dict(b, request.user), "payment": pay})
        if action == "cancel":
            res = services.cancel(b, request.user, str(request.data.get("reason", "")))
            b.refresh_from_db()
            return Response({**booking_dict(b, request.user), **res})
        if action == "meet":
            if request.user.id != b.provider.user_id:
                raise PermissionDenied("Faqat advokat")
            url = str(request.data.get("url", "")).strip()
            if not re.fullmatch(r"https://meet\.google\.com/[a-z]{3}-[a-z]{4}-[a-z]{3}/?", url):
                return Response({"detail": "https://meet.google.com/abc-defg-hij"}, status=400)
            updated = Booking.objects.filter(pk=b.pk, provider__user=request.user, mode="video",
                                             status__in=["accepted", "reminded"]).update(meeting_url=url.rstrip("/"))
            if not updated:
                return Response({"detail": "Google Meet faqat tasdiqlangan video konsultatsiya uchun."}, status=409)
            b.refresh_from_db()
            audit("booking.meet", b, "Google Meet", owner_id=b.client_id)
            return Response(booking_dict(b, request.user))
        if action == "reschedule":
            services.reschedule(b, request.user, int(request.data.get("slot", 0)))
            return Response(booking_dict(b, request.user))
        if action == "dispute":
            from app.services.payments import open_dispute
            dispute = open_dispute(b, request.user, request.data.get("reason", "other"),
                                   str(request.data.get("description", "")), request.data.get("evidence", []))
            return Response({"dispute_id": dispute.id, "due_at": dispute.due_at}, status=201)
        if action in ("start", "complete", "no-show"):
            if request.user.id != b.provider.user_id:
                raise PermissionDenied("Faqat advokat")
            return Response(_lawyer_progress(b, action, request.user))
        return Response(status=404)


def _lawyer_progress(b: Booking, action: str, user) -> dict:
    from app.models.marketplace import Consultation
    now = timezone.now()
    cons, _ = Consultation.objects.get_or_create(booking=b)
    if action == "start" and b.status in ("accepted", "reminded"):
        cons.started_at = now
        cons.save(update_fields=["started_at"])
    elif action == "complete" and b.status in ("accepted", "reminded"):
        cons.ended_at = now
        cons.save(update_fields=["ended_at"])
        b.status, b.completed_at = "completed", now
        b.save(update_fields=["status", "completed_at"])
        ProviderProfile.objects.filter(pk=b.provider_id).update(completed_count=b.provider.completed_count + 1)
        from app.services.dispatch import notify
        notify(b.client, "booking", "Konsultatsiya bo'lib o'tdi",
               "Advokat xulosani tasdiqlagach ko'rasiz. 30 kun ichida baho qoldirishingiz mumkin.",
               related=("Booking", b.id))
    elif action == "no-show" and b.status in ("accepted", "reminded"):
        b.status = "no_show"
        b.save(update_fields=["status"])
    else:
        return {"detail": f"Holat: {b.get_status_display()}"}
    audit(f"booking.{action}", b, f"Konsultatsiya: {action}", owner_id=b.client_id)
    return booking_dict(b, user)


class IntakeBriefShareView(APIView):
    """POST /bookings/{id}/intake-brief/share/ — mijoz qaysi fayl va brief ulashilishini tanlaydi (BR-08)."""

    def post(self, request, pk):
        b = _booking_for(request, pk)
        if b.client_id != request.user.id:
            raise PermissionDenied("Faqat mijoz ulashadi")
        from app.models.documents import Document
        file_ids = [int(x) for x in request.data.get("file_ids", [])]
        files = list(Document.objects.filter(owner=request.user, id__in=file_ids, deleted_at__isnull=True))
        if len(files) != len(set(file_ids)):
            return Response({"detail": "Faqat o'z hujjatlaringizni ulashing"}, status=400)
        include_brief = bool(request.data.get("include_brief", True))
        days = int(request.data.get("days", 30))
        content = build_brief(request.user, b.conversation, files)
        if request.data.get("edits"):
            content.update({k: v for k, v in request.data["edits"].items() if k in content})
        consent = ConsentGrant.objects.create(owner=request.user, grantee=b.provider.user, purpose="intake",
                                              booking_id=b.id, file_ids=[f.id for f in files],
                                              include_brief=include_brief,
                                              expires_at=timezone.now() + timedelta(days=days))
        brief, _ = IntakeBrief.objects.update_or_create(booking=b, defaults={
            "content": content, "shared_file_ids": [f.id for f in files], "include_brief": include_brief,
            "consent_id": consent.id, "client_approved_at": timezone.now()})
        audit("consent.grant", consent, "Intake brief ulashildi", {"files": consent.file_ids, "brief": include_brief},
              consent_id=consent.id)
        return Response({"brief": content, "consent_id": consent.id, "expires_at": consent.expires_at}, status=201)


class IntakeBriefView(APIView):
    def get(self, request, pk):
        b = _booking_for(request, pk)
        brief = getattr(b, "brief", None)
        if brief is None:
            if b.client_id == request.user.id:
                return Response({"preview": build_brief(request.user, b.conversation, []), "shared": False})
            return Response(status=404)
        if b.client_id != request.user.id:
            consent = active_consent(b.client_id, request.user.id, brief=True, booking_id=b.id)
            if consent is None:
                audit("access.denied", brief, "Brief roziligi yo'q yoki bekor qilingan", owner_id=b.client_id)
                raise PermissionDenied("Mijoz roziligi yo'q yoki bekor qilingan")
            log_access(b.client, request.user, brief, "intake", consent.id, title=f"Intake brief #{b.id}")
            audit("brief.view", brief, "Advokat intake briefni ko'rdi", owner_id=b.client_id, consent_id=consent.id)
            files = [fid for fid in brief.shared_file_ids if consent.covers_file(fid)]
        else:
            files = brief.shared_file_ids
        from app.models.documents import Document
        docs = Document.objects.filter(id__in=files, deleted_at__isnull=True)
        return Response({"brief": brief.content if (brief.include_brief or b.client_id == request.user.id) else {},
                         "files": [{"id": d.id, "title": d.title, "kind": d.kind, "pages": d.pages} for d in docs],
                         "client_approved_at": brief.client_approved_at, "consent_id": brief.consent_id, "shared": True})


class ChatView(APIView):
    """F-7.6: chat konsultatsiya. Advokat chatga bron qabul qilingandan keyin kiradi."""

    def get(self, request, pk):
        b = _booking_for(request, pk)
        if request.user.id == b.provider.user_id and b.status not in ("accepted", "reminded", "completed", "finalized"):
            raise PermissionDenied("Chat bron qabul qilingandan keyin ochiladi")
        msgs = b.messages.select_related("sender", "document")
        ChatMessage.objects.filter(booking=b, read_at__isnull=True).exclude(sender=request.user).update(read_at=timezone.now())
        return Response([{"id": m.id, "sender": m.sender.display_name, "mine": m.sender_id == request.user.id,
                          "text": decrypt_text(m.text_enc), "created_at": m.created_at,
                          "document": {"id": m.document.id, "title": m.document.title} if m.document else None}
                         for m in msgs])

    def post(self, request, pk):
        b = _booking_for(request, pk)
        if b.status not in ("accepted", "reminded", "completed"):
            return Response({"detail": "Chat faqat qabul qilingan konsultatsiyada ishlaydi"}, status=409)
        doc = None
        if request.data.get("document_id"):
            from app.models.documents import Document
            doc = Document.objects.filter(pk=request.data["document_id"], owner=request.user).first()
            if doc is None:
                return Response({"detail": "Hujjat topilmadi"}, status=400)
            if request.user.id == b.client_id:
                ConsentGrant.objects.create(owner=request.user, grantee=b.provider.user, purpose="intake",
                                            booking_id=b.id, file_ids=[doc.id],
                                            expires_at=timezone.now() + timedelta(days=30))
        text = str(request.data.get("text", "")).strip()[:4000]
        if not text and not doc:
            return Response({"detail": "Xabar bo'sh"}, status=400)
        m = ChatMessage.objects.create(booking=b, sender=request.user, text_enc=encrypt_text(text), document=doc)
        from app.services.dispatch import notify
        other = b.provider.user if request.user.id == b.client_id else b.client
        notify(other, "booking", "Yangi xabar", f"{request.user.display_name}: {text[:80]}", related=("Booking", b.id))
        return Response({"id": m.id, "created_at": m.created_at}, status=201)


class SummaryView(APIView):
    """GET — mijoz faqat tasdiqlangan xulosani ko'radi (SR-10, AC-22); advokat qoralamani ham ko'radi."""

    def get(self, request, pk):
        b = _booking_for(request, pk)
        s = getattr(b, "summary", None)
        if s is None:
            return Response({"detail": "Xulosa hali yo'q"}, status=404)
        if request.user.id == b.client_id:
            if not s.approved_at:
                return Response({"detail": "Advokat xulosani hali tasdiqlamagan"}, status=404)
            return Response({"text": decrypt_text(s.final_enc), "action_plan": s.action_plan,
                             "approved_at": s.approved_at, "approved_by": s.approved_by.display_name,
                             "badge": f"Advokat tasdiqladi, {timezone.localtime(s.approved_at):%d.%m.%Y}"})
        return Response({"draft": decrypt_text(s.draft_enc), "final": decrypt_text(s.final_enc),
                         "action_plan": s.action_plan, "approved_at": s.approved_at})


class ReviewCreateView(APIView):
    """POST /consultations/{id}/reviews/ — AC-23: 'Bo'lib o'tdi' bo'lmasa 403."""

    def post(self, request, pk):
        b = _booking_for(request, pk)
        if b.client_id != request.user.id or not _can_review(b):
            audit("review.denied", b, "Sharh yozish taqiqlangan holatda", owner_id=b.client_id)
            raise PermissionDenied("Sharh faqat bo'lib o'tgan konsultatsiyadan keyin 30 kun ichida yoziladi")
        score = int(request.data.get("score", 0))
        if not 1 <= score <= 5:
            return Response({"detail": "Baho 1 dan 5 gacha"}, status=400)
        r = Review.objects.create(booking=b, client=request.user, provider=b.provider, score=score,
                                  text=str(request.data.get("text", ""))[:2000])
        from app.services.fraud import check_review
        check_review(r)
        audit("review.create", r, f"Sharh {score}★ (moderatsiyada)")
        return Response({"id": r.id, "status": r.status}, status=201)


class AgreementView(APIView):
    """F-10.1: shartnoma matni va OneID/E-IMZO bilan qabul (sandbox)."""

    def get(self, request, pk):
        b = _booking_for(request, pk)
        a = getattr(b, "agreement", None)
        if a is None:
            return Response(status=404)
        return Response({"text": a.text, "status": a.status, "accepted_at": a.accepted_at, "accepted_via": a.accepted_via})

    def post(self, request, pk):
        b = _booking_for(request, pk)
        a = getattr(b, "agreement", None)
        if a is None or b.client_id != request.user.id:
            return Response(status=404)
        via = request.data.get("via", "oneid")
        if via == "oneid" and not request.user.oneid_verified_at and not settings.DEMO_MODE:
            return Response({"detail": "Avval OneID orqali identifikatsiyadan o'ting"}, status=400)
        a.status, a.accepted_via, a.accepted_at = "accepted", via, timezone.now()
        a.save()
        audit("agreement.accept", a, f"Yuridik yordam shartnomasi qabul qilindi ({via})", owner_id=b.client_id)
        return Response({"status": a.status, "accepted_at": a.accepted_at})


class PowerOfAttorneyView(APIView):
    """F-10.2: Vakolat.uz da yaratish havolasi va raqam bo'yicha tekshirish (sandbox: format tekshiruvi)."""

    def get(self, request, pk):
        b = _booking_for(request, pk)
        return Response({"create_url": "https://vakolat.uz", "items": [
            {"id": p.id, "number": p.number, "status": p.status, "checked_at": p.checked_at, "url": p.url}
            for p in b.powers.all()]})

    def post(self, request, pk):
        import re
        b = _booking_for(request, pk)
        number = str(request.data.get("number", "")).strip()
        status = "valid" if re.fullmatch(r"[A-Z0-9\-]{6,32}", number.upper()) else "invalid"
        p = PowerOfAttorney.objects.create(booking=b, number=number, status=status, checked_at=timezone.now(),
                                           url=f"https://vakolat.uz/check/{number}")
        audit("poa.check", p, f"Ishonchnoma tekshirildi: {status}", owner_id=b.client_id)
        return Response({"id": p.id, "status": p.status}, status=201)
