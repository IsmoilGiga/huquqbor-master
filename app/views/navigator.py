"""E-2 / E-11 API: saralash, manbali javob (SSE), sitatalar, fikr, advokat tasdig'i, shoshilinch ekran, davlat yordami,
pro bono, ovozli savol."""
from __future__ import annotations

import json
import time
from datetime import date

from django.db import transaction
from django.http import StreamingHttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.renderers import BaseRenderer, JSONRenderer
from rest_framework.response import Response
from rest_framework.views import APIView

from app.services import ai_gateway as gateway
from app.models.ai import GoldenItem
from app.services.infra import AIRate, audit, jsonable

from app.services import legal_aid as aid
from app.services.answer import compose, daily_limit_reached, emergency_payload, is_follow_up
from app.models.navigator import AnswerFeedback, ApprovedAnswer, Citation, Conversation, LegalAidCheck, Message, ProBonoPartner, Referral
from app.services.triage import triage


def _interface_locale(request):
    tag = request.headers.get("Accept-Language", "").split(",")[0].strip().lower()
    return {"ru": "ru", "ru-ru": "ru", "uz-latn": "uz-latn", "uz-cyrl": "uz-cyrl"}.get(tag)


class TriageView(APIView):
    """POST /navigator/triage/ — AC-01: 3 s ichida soha, U-daraja, muddat belgisi va ≤ 4 savol."""
    permission_classes = [AllowAny]
    throttle_classes = [AIRate]

    def post(self, request):
        text = str(request.data.get("text", "")).strip()
        if not text:
            return Response({"detail": "Savol matnini yozing"}, status=400)
        with gateway.timer() as t:
            result = triage(text, locale=_interface_locale(request))
        result["event_date"] = result["event_date"].isoformat() if result["event_date"] else None
        if result["emergency"]:
            result["emergency_screen"] = emergency_payload(result["lang"], result.get("triage", result))
        gateway.record("AI-01", user=request.user if request.user.is_authenticated else None, input_text=text,
                       output={k: v for k, v in result.items() if k != "emergency_screen"}, latency_ms=t["ms"])
        result["latency_ms"] = t["ms"]
        return Response(result)


class MessageSerializer(serializers.ModelSerializer):
    citations = serializers.SerializerMethodField()
    approved = serializers.SerializerMethodField()

    class Meta:
        model = Message
        fields = ["id", "role", "text", "payload", "confidence_level", "ai_generated", "checked_at", "created_at",
                  "citations", "approved"]

    def get_citations(self, obj):
        return [_citation_dict(c) for c in obj.citations.all()]

    def get_approved(self, obj):
        ap = getattr(obj, "approval", None)
        return {"by": ap.approved_by.display_name, "at": ap.approved_at} if ap else None


def _citation_dict(c: Citation) -> dict:
    a = c.article
    return {"id": c.id, "index": c.claim_index, "claim": c.claim, "quote": c.quote, "verified": c.verified,
            "article_id": a.id, "label": a.label, "title": a.title, "url": a.url, "version_id": c.version_id,
            "valid_from": c.version.valid_from, "valid_to": c.version.valid_to, "checked_at": c.version.checked_at,
            "is_demo": a.act.is_demo, "quote_start": c.quote_start, "quote_end": c.quote_end}


class ConversationSerializer(serializers.ModelSerializer):
    messages = MessageSerializer(many=True, read_only=True)

    class Meta:
        model = Conversation
        fields = ["id", "title", "area", "urgency", "deadline_risk", "lawyer_needed", "state_aid_possible", "event_date",
                  "lang", "script", "triage", "status", "created_at", "updated_at", "messages"]


class ConversationListView(APIView):
    def get(self, request):
        rows = Conversation.objects.filter(user=request.user)[:100]
        return Response([{"id": c.id, "title": c.title, "area": c.area, "urgency": c.urgency, "status": c.status,
                          "updated_at": c.updated_at} for c in rows])


class ConversationDetailView(APIView):
    def get(self, request, pk):
        conv = Conversation.objects.filter(user=request.user, pk=pk).prefetch_related(
            "messages__citations__article__act", "messages__citations__version").first()
        if conv is None:
            return Response(status=404)
        return Response(ConversationSerializer(conv).data)

    def patch(self, request, pk):
        conv = Conversation.objects.filter(user=request.user, pk=pk).first()
        if conv is None:
            return Response(status=404)
        for field in ("status", "title"):
            if field in request.data:
                setattr(conv, field, request.data[field])
        conv.save()
        return Response({"id": conv.id, "status": conv.status, "title": conv.title})


def _recent_questions(conversation):
    messages = list(conversation.messages.order_by("-id").values("role", "text", "payload")[:8])
    history = []
    for answer, question in zip(messages, messages[1:]):
        if answer["role"] != "assistant" or question["role"] != "user":
            continue
        payload = answer["payload"] or {}
        if payload.get("refused") or ("unavailable" in payload.get("flags", []) and not payload.get("general_guidance")):
            continue
        history.append(question["text"][:800])
    return list(reversed(history))


def ask(user, question: str, *, conversation_id=None, event_date: date | None = None, channel="web", locale=None) -> tuple:
    tri = triage(question, locale=locale)
    conv = Conversation.objects.filter(user=user, pk=conversation_id).first() if conversation_id else None
    history = _recent_questions(conv) if conv else []
    if history and is_follow_up(question) and tri["area"] == "general":
        matter = triage(history[-1], locale=locale)
        if matter["area"] != "general":
            tri["area"], tri["area_label"] = matter["area"], matter["area_label"]
    # Do not hold the SQLite writer lock while waiting for Gemini or backoff.
    effective_date = event_date or tri.get("event_date") or (conv.event_date if conv else None)
    result = compose(question, user=user, event_date=effective_date, tri=tri, history=history, locale=locale)
    with transaction.atomic():
        if conv is not None:
            conv = Conversation.objects.select_for_update().get(pk=conv.pk, user=user)
        if conv is None:
            conv = Conversation.objects.create(user=user, title=question[:120], channel=channel)
        conv.area = tri["area"] if conv.area == "general" or not conversation_id else conv.area
        conv.urgency = max(conv.urgency, tri["urgency"]) if conversation_id else tri["urgency"]
        conv.deadline_risk = conv.deadline_risk or tri["deadline_risk"]
        conv.lawyer_needed = conv.lawyer_needed or tri["lawyer_needed"]
        conv.state_aid_possible = conv.state_aid_possible or tri["state_aid_possible"]
        conv.event_date = effective_date
        conv.lang, conv.script = tri["lang"], tri["script"]
        conv.triage = {k: (v.isoformat() if isinstance(v, date) else v) for k, v in tri.items()}
        conv.save()
        Message.objects.create(conversation=conv, role="user", text=question)
        if result.get("emergency"):
            result["emergency_screen"] = emergency_payload(result["lang"], result.get("triage", result))
        msg = Message.objects.create(conversation=conv, role="assistant", text=result["text"], ai_generated=True,
                                     confidence_level=result["confidence"], checked_at=result["checked_at"],
                                     ai_output_id=result["ai_output_id"],
                                     payload=jsonable({k: v for k, v in result.items() if k not in ("text",)}))
        for c in result["claims"]:
            Citation.objects.create(message=msg, claim_index=c["index"], claim=c["text"], article_id=c["article_id"],
                                    version_id=c["version_id"], quote=c["quote"], quote_start=c["start"],
                                    quote_end=c["end"], verified=c["verified"])
    return conv, msg, result


class EventStreamRenderer(BaseRenderer):
    """Accept: text/event-stream so'rovlari 406 bo'lmasligi uchun (xatolar JSON ko'rinishida qaytadi)."""
    media_type = "text/event-stream"
    format = "sse"
    charset = "utf-8"

    def render(self, data, accepted_media_type=None, renderer_context=None):
        return json.dumps(data, ensure_ascii=False, default=str).encode("utf-8")


class LegalQuestionView(APIView):
    """POST /ai/legal-questions/ — SSE (Accept: text/event-stream yoki ?stream=1) yoki JSON."""
    throttle_classes = [AIRate]
    renderer_classes = [JSONRenderer, EventStreamRenderer]

    def post(self, request):
        question = str(request.data.get("question", "")).strip()
        if len(question) < 3:
            return Response({"detail": "Savolni to'liqroq yozing"}, status=400)
        if daily_limit_reached(request.user):
            return Response({"detail": "Bepul tarifdagi kunlik savollar limiti tugadi. Pro tarif — cheksiz.",
                             "code": "daily_limit"}, status=429)
        event_date = None
        if request.data.get("event_date"):
            try:
                event_date = date.fromisoformat(str(request.data["event_date"]))
            except ValueError:
                return Response({"detail": "event_date YYYY-MM-DD bo'lsin"}, status=400)
        conv, msg, result = ask(request.user, question, conversation_id=request.data.get("conversation_id"),
                                event_date=event_date, locale=_interface_locale(request))
        audit("ai.question", conv, "Huquqiy savol", {"message": msg.id, "confidence": msg.confidence_level},
              owner_id=request.user.pk)
        payload = {**{k: v for k, v in result.items() if k not in ("triage",)},
                   "conversation_id": conv.id, "message": MessageSerializer(msg).data, "triage": result["triage"],
                   "confidence_level": msg.confidence_level, "citations": [_citation_dict(c) for c in msg.citations.all()],
                   "checked_at": msg.checked_at, "ai_generated": True, "emergency_screen": result.get("emergency_screen")}
        wants_stream = "text/event-stream" in request.headers.get("Accept", "") or request.query_params.get("stream")
        if not wants_stream:
            return Response(payload)

        def events():
            yield _sse("triage", result["triage"])
            text = msg.text
            for i in range(0, len(text), 60):
                yield _sse("token", {"text": text[i:i + 60]})
                time.sleep(0.01)
            yield _sse("citations", payload["citations"])
            yield _sse("done", payload)

        resp = StreamingHttpResponse(events(), content_type="text/event-stream")
        resp["Cache-Control"] = "no-cache"
        resp["X-Accel-Buffering"] = "no"
        return resp


def _sse(event: str, data) -> str:
    return f"event: {event}\ndata: {json.dumps(data, ensure_ascii=False, default=str)}\n\n"


class AnswerCitationsView(APIView):
    def get(self, request, pk):
        msg = Message.objects.filter(pk=pk, conversation__user=request.user, role="assistant").first()
        if msg is None:
            return Response(status=404)
        return Response({"message_id": msg.id, "confidence_level": msg.confidence_level, "checked_at": msg.checked_at,
                         "citations": [_citation_dict(c) for c in msg.citations.select_related("article__act", "version")]})


class AnswerFeedbackView(APIView):
    def post(self, request, pk):
        msg = Message.objects.filter(pk=pk, conversation__user=request.user, role="assistant").first()
        if msg is None:
            return Response(status=404)
        kind = request.data.get("kind", "error")
        if kind not in dict(AnswerFeedback.KINDS):
            return Response({"detail": "Noto'g'ri tur"}, status=400)
        fb = AnswerFeedback.objects.create(message=msg, user=request.user, kind=kind,
                                           comment=str(request.data.get("comment", ""))[:2000])
        if kind == "resolved":
            msg.conversation.status = "resolved"
            msg.conversation.save(update_fields=["status"])
        audit("ai.feedback", fb, f"Javobga fikr: {kind}", owner_id=request.user.pk)
        return Response({"id": fb.id, "kind": fb.kind}, status=201)


class ApproveAnswerView(APIView):
    """F-2.6: o'z ixtisosligidagi advokat yoki legal QA javobni tasdiqlaydi; tuzatish oltin to'plamga (AI-22)."""

    def post(self, request, pk):
        user = request.user
        if user.role not in ("lawyer", "legal_qa") or not getattr(request, "mfa_passed", False):
            return Response({"detail": "Faqat advokat yoki legal QA (2FA bilan)"}, status=403)
        msg = Message.objects.select_related("conversation").filter(pk=pk, role="assistant").first()
        if msg is None:
            return Response(status=404)
        area = msg.conversation.area
        if user.role == "lawyer":
            prof = getattr(user, "provider_profile", None)
            if not prof or prof.status != "verified" or area not in (prof.areas or []):
                return Response({"detail": "Faqat o'z ixtisosligingiz bo'yicha tasdiqlay olasiz"}, status=403)
        ap, _ = ApprovedAnswer.objects.update_or_create(message=msg, defaults={
            "approved_by": user, "corrected_text": str(request.data.get("corrected_text", ""))[:8000], "area": area})
        msg.confidence_level = "lawyer_approved"
        msg.save(update_fields=["confidence_level"])
        question = msg.conversation.messages.filter(role="user", id__lt=msg.id).order_by("-id").first()
        if question:
            GoldenItem.objects.create(question=question.text, expected_area=area, approved_by=user,
                                      expected_article_ids=list(msg.citations.values_list("article_id", flat=True)),
                                      source="lawyer_correction")
        audit("ai.answer_approved", msg, "Advokat tasdiqlagan javob")
        return Response({"id": ap.id, "confidence_level": "lawyer_approved"})


class EmergencyView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(emergency_payload(request.query_params.get("lang", "uz")))


class LegalAidView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response({"questions": aid.QUESTIONS, "links": aid.LINKS})

    def post(self, request):
        res = aid.check(request.data.get("answers", {}))
        LegalAidCheck.objects.create(user=request.user if request.user.is_authenticated else None,
                                     answers=request.data.get("answers", {}), result=res["result"],
                                     reasons=res["reasons"])
        return Response(res)


class ProBonoView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        rows = ProBonoPartner.objects.filter(accepts=True)
        return Response([{"id": p.id, "name": p.name, "kind": p.kind, "areas": p.areas, "regions": p.regions,
                          "contact": p.contact, "url": p.url, "is_demo": p.is_demo} for p in rows])

    def post(self, request):
        """F-11.3: tayyor intake bilan pro bono hamkorga uzatish — faqat mijoz roziligi bilan."""
        from datetime import timedelta

        from app.models.accounts import ConsentGrant
        from app.services.brief import build_brief
        partner = ProBonoPartner.objects.filter(pk=request.data.get("partner_id"), accepts=True).first()
        conv = Conversation.objects.filter(user=request.user, pk=request.data.get("conversation_id")).first()
        if partner is None or conv is None:
            return Response({"detail": "Hamkor yoki suhbat topilmadi"}, status=400)
        if not request.data.get("consent"):
            return Response({"detail": "Ma'lumot ulashishga rozilik kerak"}, status=400)
        consent = None
        if partner.user_id:
            consent = ConsentGrant.objects.create(owner=request.user, grantee_id=partner.user_id, purpose="probono",
                                                  include_brief=True, expires_at=timezone.now() + timedelta(days=30))
        ref = Referral.objects.create(user=request.user, partner=partner, conversation=conv,
                                      brief=build_brief(request.user, conv, []),
                                      consent_id=consent.id if consent else None)
        audit("probono.referral", ref, f"Pro bono: {partner.name}", owner_id=request.user.pk)
        return Response({"id": ref.id, "status": ref.status}, status=201)


class VoiceView(APIView):
    """F-2.5, AC-36: ovozli savol → matn ko'rsatiladi va tasdiqlanadi; audio 24 soatdan keyin o'chadi."""
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    throttle_classes = [AIRate]

    def post(self, request):
        from app.services.stt import transcribe
        audio = request.FILES.get("audio")
        if audio is None:
            return Response({"detail": "audio fayl kerak"}, status=400)
        if audio.size > 10 * 1024 * 1024:
            return Response({"detail": "Audio juda katta"}, status=413)
        res = transcribe(audio.read(), hint=str(request.data.get("hint", "")))
        gateway.record("AI-20", user=request.user, input_text="[audio]", output={"text": res["text"]})
        res.pop("audio_ref", None)
        return Response(res)
