"""E-4 / E-5 API."""
from __future__ import annotations

import time
from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.http import HttpResponse
from django.utils import timezone
from rest_framework import serializers
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from app.models.accounts import ConsentGrant, active_consent
from app.services import ai_gateway as gateway
from app.services.files import read_encrypted, save_encrypted, sha256
from app.services.infra import AIRate, audit, idempotent, log_access
from app.services.security import encrypt_text, sign_link, verify_link

from app.services import doc_constructor as constructor
from app.services import doc_engine as engine
from app.services import document_review, gemini
from app.models.documents import Analysis, Comparison, Document, Finding, GeneratedDocument, Obligation, Template, TemplateVersion


class DocumentSerializer(serializers.ModelSerializer):
    low_confidence_pages = serializers.SerializerMethodField()
    latest_analysis = serializers.SerializerMethodField()

    class Meta:
        model = Document
        fields = ["id", "title", "kind", "filename", "mime", "size", "pages", "status", "rejected_reason",
                  "macros_removed", "page_confidence", "ocr_confidence", "low_confidence_pages", "lang", "script",
                  "version_of", "case", "org", "created_at", "latest_analysis"]

    def get_low_confidence_pages(self, obj):
        return [i + 1 for i, c in enumerate(obj.page_confidence or []) if c < 0.9]

    def get_latest_analysis(self, obj):
        a = obj.analyses.filter(status="done").first()
        if not a:
            return None
        counts = {s: a.findings.filter(severity=s).count() for s in ("high", "medium", "low")}
        return {"id": a.id, "created_at": a.created_at, "duration_ms": a.duration_ms, "counts": counts}


def _visible_document(request, pk) -> tuple[Document, ConsentGrant | None]:
    """Egasi — to'liq; boshqalar — faqat aniq rozilik bilan (BR-08, AC-20, AC-25, AC-26)."""
    from django.http import Http404
    from rest_framework.exceptions import PermissionDenied

    doc = Document.objects.filter(pk=pk, deleted_at__isnull=True).first()
    if doc is None:
        raise Http404
    if doc.owner_id == request.user.id:
        return doc, None
    if doc.org_id and request.user.memberships.filter(org_id=doc.org_id, status="active").exists():
        return doc, None
    consent = active_consent(doc.owner_id, request.user.id, file_id=doc.id)
    if consent:
        log_access(doc.owner, request.user, doc, consent.purpose, consent.id, title=doc.title)
        audit("document.view", doc, "Rozilik bilan ko'rildi", owner_id=doc.owner_id, consent_id=consent.id)
        return doc, consent
    related = ConsentGrant.objects.filter(owner_id=doc.owner_id, grantee=request.user).exists()
    audit("access.denied", doc, "Ulashilmagan hujjatga urinish", {"path": request.path}, owner_id=doc.owner_id)
    log_access(doc.owner, request.user, doc, "denied", allowed=False, title=doc.title)
    if related:
        raise PermissionDenied("Bu hujjat siz bilan ulashilmagan")
    raise Http404


class UploadView(APIView):
    """POST /documents/upload/ — multipart fayl (yoki fayl siz: presigned URL qaytaradi)."""
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def post(self, request):
        f = request.FILES.get("file")
        if f is None:
            doc = Document.objects.create(owner=request.user, title=str(request.data.get("title", "Hujjat"))[:255],
                                          kind=request.data.get("kind", "contract"), status="pending")
            token = sign_link("upload", doc.id, request.user.id)
            return Response({"document_id": doc.id, "upload_url": f"/api/v1/documents/upload/{token}/",
                             "expires_in": settings.FILE_LINK_MINUTES * 60}, status=201)
        doc = Document(owner=request.user, title=str(request.data.get("title") or f.name)[:255],
                       kind=request.data.get("kind", "contract"))
        if request.data.get("version_of"):
            doc.version_of = Document.objects.filter(owner=request.user, pk=request.data["version_of"]).first()
        if request.data.get("case"):
            from app.models.cases import Case
            doc.case = Case.objects.filter(owner=request.user, pk=request.data["case"]).first()
        return _store(request, doc, f.name, f.read())


class PresignedUploadView(APIView):
    parser_classes = [MultiPartParser, FormParser]

    def put(self, request, token):
        parsed = verify_link(token, "upload")
        if not parsed or parsed[1] != request.user.id:
            return Response({"detail": "Yuklash havolasi eskirgan"}, status=410)
        doc = Document.objects.filter(pk=parsed[0], owner=request.user, status="pending").first()
        f = request.FILES.get("file")
        if doc is None or f is None:
            return Response(status=404)
        return _store(request, doc, f.name, f.read())

    post = put


def _store(request, doc: Document, filename: str, data: bytes) -> Response:
    try:
        checked = engine.validate_upload(filename, data)
    except engine.UploadRejected as exc:
        if doc.pk:
            doc.status, doc.rejected_reason = "rejected", str(exc)
            doc.save(update_fields=["status", "rejected_reason"])
        audit("document.rejected", doc if doc.pk else None, str(exc), owner_id=request.user.pk)
        return Response({"detail": str(exc), "code": "upload_rejected"}, status=422)
    with gateway.timer() as t:
        try:
            pages, confs = engine.extract(checked["mime"], checked["data"])
        except (OSError, ValueError, KeyError, RuntimeError):
            return Response({"detail": "Hujjat matni o‘qilmadi. Matnni joylashtiring yoki matnli fayl yuklang."}, status=422)
    text = "\n\n".join(pages)
    det = engine.detect(text)
    doc.filename, doc.mime, doc.size, doc.pages = filename[:255], checked["mime"], len(checked["data"]), checked["pages"]
    doc.sha256 = sha256(checked["data"])
    doc.file_ref = save_encrypted(checked["data"], "documents")
    doc.macros_removed = checked["macros_removed"]
    doc.page_confidence = confs
    doc.ocr_confidence = round(min(confs), 3) if confs else 1.0
    doc.lang, doc.script = det["lang"], det["script"]
    doc.status = "ready"
    doc.set_text(text)
    doc.save()
    gateway.record("AI-05", user=request.user, input_text=f"[document {doc.id}]",
                   output={"pages": len(pages), "low_conf_pages": [i + 1 for i, c in enumerate(confs) if c < 0.9]},
                   latency_ms=t["ms"])
    audit("document.upload", doc, f"Hujjat yuklandi: {doc.title}", {"pages": doc.pages, "macros": doc.macros_removed})
    return Response(DocumentSerializer(doc).data, status=201)


class DocumentListView(APIView):
    def get(self, request):
        qs = Document.objects.filter(owner=request.user, deleted_at__isnull=True)
        if request.query_params.get("case"):
            qs = qs.filter(case_id=request.query_params["case"])
        shared = Document.objects.filter(deleted_at__isnull=True, id__in=_shared_ids(request.user))
        return Response({"results": DocumentSerializer(qs.prefetch_related("analyses"), many=True).data,
                         "shared_with_me": DocumentSerializer(shared, many=True).data})


def _shared_ids(user) -> list[int]:
    ids = []
    for c in ConsentGrant.objects.filter(grantee=user, revoked_at__isnull=True, expires_at__gt=timezone.now()):
        ids.extend(int(x) for x in c.file_ids)
    return ids


class DocumentDetailView(APIView):
    def get(self, request, pk):
        doc, consent = _visible_document(request, pk)
        data = DocumentSerializer(doc).data
        data["text"] = doc.text[:200000]
        data["shared_via_consent"] = consent.id if consent else None
        return Response(data)

    def delete(self, request, pk):
        doc = Document.objects.filter(pk=pk, owner=request.user, deleted_at__isnull=True).first()
        if doc is None:
            audit("access.denied", None, "Hujjatni o'chirish urinishi", {"id": pk})
            return Response(status=404)
        from app.services.files import delete_encrypted
        delete_encrypted(doc.file_ref)
        doc.deleted_at = timezone.now()
        doc.text_enc = ""
        doc.file_ref = ""
        doc.save(update_fields=["deleted_at", "text_enc", "file_ref"])
        audit("document.delete", doc, "Hujjat o'chirildi")
        return Response(status=204)


class FileLinkView(APIView):
    """NFR-05: fayl havolasi ≤ 15 daqiqa."""

    def post(self, request, pk):
        doc, _ = _visible_document(request, pk)
        token = sign_link("file", doc.id, request.user.id)
        return Response({"url": f"/api/v1/files/{token}/", "expires_in": settings.FILE_LINK_MINUTES * 60})


class FileDownloadView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, token):
        from django.contrib.auth import get_user_model
        parsed = verify_link(token, "file")
        if not parsed:
            return Response({"detail": "Havola eskirgan"}, status=410)
        doc = Document.objects.filter(pk=parsed[0], deleted_at__isnull=True).first()
        user = get_user_model().objects.filter(pk=parsed[1]).first()
        if doc is None or user is None:
            return Response(status=404)
        if doc.owner_id != user.id and not active_consent(doc.owner_id, user.id, file_id=doc.id) \
                and not (doc.org_id and user.memberships.filter(org_id=doc.org_id, status="active").exists()):
            return Response(status=403)   # NFR-17: rozilik bekor qilinsa havola ham ishlamaydi
        resp = HttpResponse(read_encrypted(doc.file_ref), content_type=doc.mime or "application/octet-stream")
        resp["Content-Disposition"] = f'inline; filename="{doc.filename or "hujjat"}"'
        resp["Cache-Control"] = "no-store"
        return resp


def _analysis_dict(a: Analysis) -> dict:
    return {
        "id": a.id, "document": a.document_id, "status": a.status, "created_at": a.created_at,
        "duration_ms": a.duration_ms, "clauses": a.clauses, "summary": a.summary,
        "disclaimer": "AI tomonidan yaratilgan · tavsiyaviy. Advokat ekspertizasi o'rnini bosmaydi.",
        "findings": [{"id": f.id, "clause_ref": f.clause_ref, "risk_type": f.risk_type, "severity": f.severity,
                      "title": f.title, "explanation": f.explanation, "excerpt": f.excerpt, "span_start": f.span_start,
                      "span_end": f.span_end, "page": f.page, "recommendation": f.recommendation,
                      "norm": ({"article_id": f.norm_article.id, "label": f.norm_article.label, "url": f.norm_article.url,
                                "is_demo": f.norm_article.act.is_demo} if f.norm_article else None)}
                     for f in a.findings.select_related("norm_article__act")],
        "obligations": [{"id": o.id, "party": o.party, "action": o.action, "due_date": o.due_date,
                         "due_text": o.due_text, "amount": o.amount, "clause_ref": o.clause_ref,
                         "added_to_calendar_at": o.added_to_calendar_at} for o in a.obligations.all()],
    }


class AnalyzeView(APIView):
    """POST /documents/{id}/analyze/ — AC-09: ≤ 60 s; har topilma band va asl matn bilan."""
    throttle_classes = [AIRate]

    def post(self, request, pk):
        doc = Document.objects.filter(pk=pk, deleted_at__isnull=True).first()
        if doc is None or (doc.owner_id != request.user.id and not (
                doc.org_id and request.user.memberships.filter(org_id=doc.org_id, status="active").exists())):
            audit("access.denied", doc, "Begona hujjatni tahlil qilish urinishi", owner_id=getattr(doc, "owner_id", None))
            return Response(status=404)
        if doc.status != "ready":
            return Response({"detail": "Hujjat tayyor emas"}, status=400)
        if not doc.text.strip():
            return Response({"detail": "Hujjat matni o‘qilmadi. Matnni joylashtiring yoki matnli fayl yuklang.", "code": "unreadable"}, status=422)
        if request.user.plan == "free" and not doc.org_id and not (settings.DEBUG and settings.DEMO_MODE):
            month_start = timezone.localdate().replace(day=1)
            used = Analysis.objects.filter(document__owner=request.user, created_at__date__gte=month_start,
                                           status="done").exclude(document=doc).values("document_id").distinct().count()
            if used >= settings.FREE_MONTHLY_ANALYSES and not doc.analyses.exists():
                return Response({"detail": "Bepul tarifda oyiga 1 ta tahlil. Pro tarif — cheksiz.", "code": "plan_limit"},
                                status=429)
        use_gemini = request.data.get("gemini") is True
        lang = request.data.get("language") or doc.lang
        script = request.data.get("script")
        if script not in ("cyrl", "latn"):
            script = "cyrl" if request.headers.get("Accept-Language", "").lower().startswith("uz-cyrl") else "latn"
        review_locale = "ru" if lang == "ru" else ("uz-Cyrl" if script == "cyrl" else "uz-Latn")
        return Response(_analysis_dict(run_analysis(doc, request.user, use_gemini=use_gemini,
                                                     lang=review_locale)), status=201)


def run_analysis(doc: Document, user, *, use_gemini=False, lang="uz") -> Analysis:
    started = time.perf_counter()
    text = doc.text
    review = document_review.review(text, [doc.owner.full_name, user.full_name], lang) if use_gemini else None
    with transaction.atomic():
        return _save_analysis(doc, user, text, started, review)


def _save_analysis(doc, user, text, started, review):
    analysis = Analysis.objects.create(document=doc)
    offsets, pos = [], 0
    for chunk in text.split("\n\n"):
        offsets.append(pos)
        pos += len(chunk) + 2
    findings, clauses = engine.analyze(text, doc.kind, offsets[: max(1, doc.pages)])
    for f in findings:
        Finding.objects.create(analysis=analysis, **f)
    for o in engine.extract_obligations(engine.prepare(text)):
        Obligation.objects.create(analysis=analysis, **o)
    analysis.clauses = clauses
    analysis.summary = {"high": sum(f["severity"] == "high" for f in findings),
                        "medium": sum(f["severity"] == "medium" for f in findings),
                        "low": sum(f["severity"] in ("low", "info") for f in findings),
                        "injection": any(f["risk_type"] == "injection" for f in findings),
                        "obligations": analysis.obligations.count(),
                        "low_confidence_pages": [i + 1 for i, c in enumerate(doc.page_confidence or []) if c < 0.9]}
    analysis.duration_ms = int((time.perf_counter() - started) * 1000)
    analysis.status = "done"
    metrics = analysis.summary.copy()
    previous = doc.analyses.filter(status="done", summary__gemini__status="done").exclude(pk=analysis.pk).first()
    if previous and (review is None or review.get("status") not in ("done", "off_topic")):
        analysis.summary["gemini"] = previous.summary["gemini"]
        analysis.summary["previous_review"] = True
        if review:
            analysis.summary["review_error"] = review["status"]
    if review is not None:
        if not analysis.summary.get("previous_review"):
            analysis.summary["gemini"] = review
        metrics["review_status"] = review["status"]
    used = bool(review and review["status"] in ("done", "off_topic"))
    out = gateway.record("AI-06", user=user, input_text=f"[document {doc.id}]", output=metrics,
                         model=gemini.response_model() if used else None, llm_used=used,
                         error=("Gemini: " + review["status"]) if review and not used else "",
                         flags=["prompt_injection"] if analysis.summary["injection"] else [],
                         latency_ms=analysis.duration_ms)
    analysis.ai_output = out
    analysis.save()
    audit("document.analyze", doc, "Shartnoma tahlili", metrics, owner_id=doc.owner_id)
    return analysis


class AnalysisView(APIView):
    def get(self, request, pk):
        doc, _ = _visible_document(request, pk)
        a = doc.analyses.filter(status="done").first()
        if a is None:
            return Response({"detail": "Tahlil hali yo'q"}, status=404)
        return Response(_analysis_dict(a))


class ObligationCalendarView(APIView):
    """AC-12: kalendarga faqat foydalanuvchi tasdiqlagandan keyin qo'shiladi."""

    def post(self, request, pk, oid):
        from app.models.cases import Deadline
        o = Obligation.objects.select_related("analysis__document").filter(
            pk=oid, analysis__document_id=pk, analysis__document__owner=request.user).first()
        if o is None:
            return Response(status=404)
        if not request.data.get("confirm"):
            return Response({"detail": "Tasdiqlash kerak (confirm=true)"}, status=400)
        due = o.due_date or (timezone.localdate() + timedelta(days=int(request.data.get("days", 7))))
        if request.data.get("due_date"):
            from datetime import date
            due = date.fromisoformat(request.data["due_date"])
        dl = Deadline.objects.create(owner=request.user, case=o.analysis.document.case, title=o.action[:200],
                                     start_date=timezone.localdate(), due_at=due, source="obligation", estimated=False,
                                     note=f"Shartnoma {o.clause_ref}-band" if o.clause_ref else "Shartnomadan")
        o.added_to_calendar_at = timezone.now()
        o.deadline = dl
        o.save(update_fields=["added_to_calendar_at", "deadline"])
        audit("calendar.add", dl, "Majburiyat kalendarga qo'shildi")
        return Response({"deadline_id": dl.id, "due_at": dl.due_at}, status=201)


class CompareView(APIView):
    throttle_classes = [AIRate]

    def post(self, request):
        a = Document.objects.filter(owner=request.user, pk=request.data.get("doc_a"), deleted_at__isnull=True).first()
        b = Document.objects.filter(owner=request.user, pk=request.data.get("doc_b"), deleted_at__isnull=True).first()
        if not a or not b:
            return Response({"detail": "Ikkala hujjatni tanlang"}, status=400)
        with gateway.timer() as t:
            result = engine.compare(engine.prepare(a.text), engine.prepare(b.text))
        cmp_ = Comparison.objects.create(owner=request.user, doc_a=a, doc_b=b, result=result)
        gateway.record("AI-08", user=request.user, input_text=f"[compare {a.id} {b.id}]", output=result["summary"],
                       latency_ms=t["ms"])
        audit("document.compare", cmp_, "Ikki versiya solishtirildi")
        return Response({"id": cmp_.id, "doc_a": a.id, "doc_b": b.id, **result}, status=201)


class SendReportView(APIView):
    """F-4.6: tahlil hisobotini advokatga — faqat rozilik bilan."""

    def post(self, request, pk):
        from app.models.marketplace import ProviderProfile
        from app.services.dispatch import notify
        doc = Document.objects.filter(pk=pk, owner=request.user, deleted_at__isnull=True).first()
        prov = ProviderProfile.objects.filter(pk=request.data.get("provider_id"), status="verified").first()
        if doc is None or prov is None:
            return Response(status=404)
        consent = ConsentGrant.objects.create(owner=request.user, grantee=prov.user, purpose="report",
                                              file_ids=[doc.id], expires_at=timezone.now() + timedelta(
                                                  days=int(request.data.get("days", 7))))
        notify(prov.user, "booking", "Mijoz hujjat tahlilini yubordi",
               f"{request.user.display_name} '{doc.title}' bo'yicha tahlilni ulashdi (rozilik {consent.expires_at:%d.%m}).")
        audit("consent.grant", consent, "Hisobot advokatga yuborildi", {"document": doc.id}, consent_id=consent.id)
        return Response({"consent_id": consent.id, "expires_at": consent.expires_at}, status=201)


# ------------------------------------------------------------------ konstruktor
class TemplateListView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        rows = []
        for t in Template.objects.prefetch_related("versions"):
            v = t.current
            if v is None:
                continue
            rows.append({"id": t.id, "code": t.code, "title": t.title, "area": t.area, "kind": t.kind,
                         "description": t.description, "version": v.version, "approved_at": v.approved_at,
                         "fields_count": len(v.fields), "is_premium": t.is_premium})
        return Response(rows)


class TemplateDetailView(APIView):
    permission_classes = [AllowAny]

    def get(self, request, pk):
        t = Template.objects.filter(pk=pk).first()
        v = t.current if t else None
        if v is None:
            return Response(status=404)
        return Response({"id": t.id, "title": t.title, "area": t.area, "kind": t.kind, "description": t.description,
                         "filing_place": t.filing_place, "state_duty_url": t.state_duty_url,
                         "attachments": t.attachments, "version_id": v.id, "version": v.version, "fields": v.fields,
                         "rules": v.rules, "law_refs": v.law_refs, "approved_at": v.approved_at,
                         "approved_by": v.approved_by.display_name if v.approved_by else None, "preview": v.body})


class GenerateView(APIView):
    """POST /documents/generate/ — Idempotency-Key majburiy."""

    @idempotent("documents.generate")
    def post(self, request):
        v = TemplateVersion.objects.select_related("template").filter(pk=request.data.get("template_version"),
                                                                       status="approved").first()
        if v is None:
            return Response({"detail": "Shablon tasdiqlangan versiyasi topilmadi"}, status=400)
        answers = request.data.get("answers", {}) or {}
        missing, conflicts = constructor.check(v.fields, v.rules, answers)
        if (missing or conflicts) and not request.data.get("continue_as_draft"):
            return Response({"ok": False, "missing_fields": missing, "conflicts": conflicts, "can_continue_as_draft": True,
                             "detail": "Bo'sh yoki ziddiyatli maydonlar bor. Davom etsangiz, hujjat QORALAMA belgisi bilan "
                                       "chiqadi (AC-14)."}, status=200)
        body = constructor.render(v.body, v.fields, answers)
        gen = GeneratedDocument.objects.create(owner=request.user, template_version=v, title=v.template.title,
                                               answers=answers, missing_fields=missing, conflicts=conflicts,
                                               body_enc=encrypt_text(body), is_draft=bool(missing or conflicts),
                                               lawyer_review_requested=bool(request.data.get("lawyer_review")))
        gateway.record("AI-09", user=request.user, input_text=f"[template {v.id}]",
                       output={"missing": len(missing), "conflicts": len(conflicts)})
        audit("document.generate", gen, f"Hujjat yaratildi: {gen.title}", {"draft": gen.is_draft})
        return Response({"ok": True, "id": gen.id, "title": gen.title, "is_draft": gen.is_draft, "body": body,
                         "missing_fields": missing, "conflicts": conflicts,
                         "filing_place": v.template.filing_place, "state_duty_url": v.template.state_duty_url,
                         "attachments": v.template.attachments}, status=201)


class GeneratedListView(APIView):
    def get(self, request):
        rows = GeneratedDocument.objects.filter(owner=request.user).select_related("template_version__template")[:100]
        return Response([{"id": g.id, "title": g.title, "is_draft": g.is_draft, "created_at": g.created_at,
                          "template": g.template_version.template.code} for g in rows])


class GeneratedExportView(APIView):
    def get(self, request, pk):
        gen = GeneratedDocument.objects.filter(pk=pk, owner=request.user).first()
        if gen is None:
            return Response(status=404)
        fmt = request.query_params.get("fmt", "pdf")   # "format" — DRF kontent tanlovi uchun band
        if fmt == "docx":
            data = constructor.export_docx(gen.title, gen.body, draft=gen.is_draft)
            ctype = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        else:
            data = constructor.export_pdf(gen.title, gen.body, draft=gen.is_draft)
            ctype, fmt = "application/pdf", "pdf"
        resp = HttpResponse(data, content_type=ctype)
        name = f"{gen.template_version.template.code}{'_QORALAMA' if gen.is_draft else ''}.{fmt}"
        resp["Content-Disposition"] = f'attachment; filename="{name}"'
        audit("document.export", gen, f"Eksport {fmt}")
        return resp
