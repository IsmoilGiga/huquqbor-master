"""E-12 biznes kabineti API va AI-21 shartnoma monitoringi."""
from __future__ import annotations

from datetime import timedelta

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied
from rest_framework.response import Response
from rest_framework.views import APIView

from app.models.accounts import User, normalize_phone
from app.services import ai_gateway as gateway
from app.services.infra import audit

from app.models.org import Approval, Contract, ContractObligation, HoursPackage, Member, Organization

WRITE_ROLES = ("admin", "lawyer", "manager")


def membership(user, roles=None) -> Member:
    m = Member.objects.filter(user=user, status="active").select_related("org").first()
    if m is None:
        raise PermissionDenied("Biznes kabineti yo'q. Avval kompaniya yarating")
    if roles and m.role not in roles:
        raise PermissionDenied("Bu amal sizning rolingiz uchun emas")
    return m


class OrgView(APIView):
    def get(self, request):
        m = Member.objects.filter(user=request.user, status="active").select_related("org").first()
        if m is None:
            return Response({"org": None})
        o = m.org
        return Response({"org": {"id": o.id, "name": o.name, "tin": o.tin, "plan": o.plan}, "my_role": m.role})

    @transaction.atomic
    def post(self, request):
        if Member.objects.filter(user=request.user, status="active").exists():
            return Response({"detail": "Siz allaqachon kompaniya a'zosisiz"}, status=400)
        name = str(request.data.get("name", "")).strip()
        if not name:
            return Response({"detail": "Kompaniya nomi kerak"}, status=400)
        o = Organization.objects.create(name=name[:200], tin=str(request.data.get("tin", ""))[:16], created_by=request.user)
        Member.objects.create(org=o, user=request.user, role="admin")
        if request.user.role == "client":
            request.user.role = "business"
            request.user.save(update_fields=["role"])
        audit("org.create", o, f"Kompaniya: {o.name}")
        return Response({"id": o.id, "name": o.name}, status=201)


class MembersView(APIView):
    def get(self, request):
        m = membership(request.user)
        return Response([{"id": x.id, "name": x.user.display_name if x.user else x.invited_phone, "phone": x.user.phone if x.user else x.invited_phone,
                          "role": x.role, "role_label": x.get_role_display(), "status": x.status}
                         for x in m.org.members.select_related("user").exclude(status="removed")])

    def post(self, request):
        m = membership(request.user, ("admin",))
        phone = normalize_phone(request.data.get("phone", ""))
        role = request.data.get("role", "viewer")
        if role not in dict(Member.ROLES):
            return Response({"detail": "Rol noto'g'ri"}, status=400)
        user = User.objects.filter(phone=phone).first()
        if user and Member.objects.filter(org=m.org, user=user).exists():
            return Response({"detail": "Bu foydalanuvchi allaqachon a'zo"}, status=400)
        if user is None:
            user = User.objects.create_user(phone=phone, role="business")
        new = Member.objects.create(org=m.org, user=user, role=role, invited_phone=phone)
        if user.role == "client":
            user.role = "business"
            user.save(update_fields=["role"])
        audit("org.member_add", new, f"A'zo: {phone} ({role})")
        return Response({"id": new.id}, status=201)

    def patch(self, request):
        m = membership(request.user, ("admin",))
        target = Member.objects.filter(org=m.org, pk=request.data.get("id")).first()
        if target is None:
            return Response(status=404)
        if "role" in request.data:
            target.role = request.data["role"]
        if request.data.get("remove"):
            target.status = "removed"
        target.save()
        return Response({"id": target.id, "role": target.role, "status": target.status})


class ContractSerializer(serializers.ModelSerializer):
    obligations_open = serializers.SerializerMethodField()
    approvals = serializers.SerializerMethodField()
    days_left = serializers.SerializerMethodField()

    class Meta:
        model = Contract
        fields = ["id", "title", "counterparty", "document", "value", "currency", "start_date", "end_date",
                  "auto_renewal", "notice_days", "status", "risk_level", "created_at", "obligations_open", "approvals",
                  "days_left"]
        read_only_fields = ["risk_level", "created_at"]

    def get_obligations_open(self, obj):
        return obj.obligations.filter(status="open").count()

    def get_approvals(self, obj):
        return [{"id": a.id, "step": a.step, "approver": a.approver.user.display_name if a.approver.user else "",
                 "decision": a.decision, "comment": a.comment, "decided_at": a.decided_at} for a in obj.approvals.all()]

    def get_days_left(self, obj):
        return (obj.end_date - timezone.localdate()).days if obj.end_date else None


class ContractsView(APIView):
    def get(self, request):
        m = membership(request.user)
        return Response(ContractSerializer(m.org.contracts.all(), many=True).data)

    def post(self, request):
        m = membership(request.user, WRITE_ROLES)
        s = ContractSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        c = s.save(org=m.org, owner=m)
        if c.document_id:
            _import_obligations(c)
        audit("org.contract_add", c, f"Shartnoma portfelga: {c.title}")
        return Response(ContractSerializer(c).data, status=201)


def _import_obligations(c: Contract):
    """Hujjat tahlilidagi majburiyatlar va xatar darajasi portfelga o'tadi."""
    from app.views.documents import run_analysis
    doc = c.document
    if doc.org_id != c.org_id:
        doc.org = c.org
        doc.save(update_fields=["org"])
    a = doc.analyses.filter(status="done").first() or run_analysis(doc, c.org.created_by)
    for o in a.obligations.all():
        ContractObligation.objects.create(contract=c, party=o.party, action=o.action[:255], due_date=o.due_date,
                                          amount=o.amount)
    c.risk_level = "high" if a.summary.get("high") else "medium" if a.summary.get("medium") else "low"
    c.save(update_fields=["risk_level"])


class ContractDetailView(APIView):
    def patch(self, request, pk):
        m = membership(request.user, WRITE_ROLES)
        c = Contract.objects.filter(org=m.org, pk=pk).first()
        if c is None:
            return Response(status=404)
        s = ContractSerializer(c, data=request.data, partial=True)
        s.is_valid(raise_exception=True)
        s.save()
        return Response(s.data)


class ObligationsView(APIView):
    def get(self, request, pk):
        m = membership(request.user)
        c = Contract.objects.filter(org=m.org, pk=pk).first()
        if c is None:
            return Response(status=404)
        return Response(list(c.obligations.values()))

    def post(self, request, pk):
        m = membership(request.user, WRITE_ROLES)
        c = Contract.objects.filter(org=m.org, pk=pk).first()
        if c is None:
            return Response(status=404)
        o = ContractObligation.objects.create(contract=c, party=str(request.data.get("party", ""))[:120],
                                              action=str(request.data.get("action", ""))[:255],
                                              due_date=request.data.get("due_date") or None,
                                              amount=str(request.data.get("amount", ""))[:64])
        return Response({"id": o.id}, status=201)

    def patch(self, request, pk):
        m = membership(request.user, WRITE_ROLES)
        o = ContractObligation.objects.filter(contract__org=m.org, contract_id=pk, pk=request.data.get("id")).first()
        if o is None:
            return Response(status=404)
        o.status = request.data.get("status", "done")
        o.save(update_fields=["status"])
        return Response({"id": o.id, "status": o.status})


class ApprovalsView(APIView):
    """F-12.3: kelishishga yuborish va qaror."""

    def post(self, request, pk):
        m = membership(request.user, WRITE_ROLES)
        c = Contract.objects.filter(org=m.org, pk=pk).first()
        if c is None:
            return Response(status=404)
        approvers = Member.objects.filter(org=m.org, pk__in=request.data.get("approvers", []), status="active")
        if not approvers:
            return Response({"detail": "Kelishuvchilarni tanlang"}, status=400)
        c.approvals.all().delete()
        for i, a in enumerate(approvers, start=1):
            Approval.objects.create(contract=c, step=i, approver=a)
        c.status = "review"
        c.save(update_fields=["status"])
        from app.services.dispatch import notify
        first = approvers[0]
        if first.user:
            notify(first.user, "system", "Shartnoma kelishuvga yuborildi", c.title)
        return Response(ContractSerializer(c).data, status=201)

    def patch(self, request, pk):
        m = membership(request.user)
        a = Approval.objects.filter(contract__org=m.org, contract_id=pk, approver=m, decision="pending").first()
        if a is None:
            return Response({"detail": "Sizdan kutilayotgan kelishuv yo'q"}, status=404)
        earlier = Approval.objects.filter(contract_id=pk, step__lt=a.step).exclude(decision="approved").exists()
        if earlier:
            return Response({"detail": "Oldingi bosqich hali tasdiqlanmagan"}, status=409)
        decision = request.data.get("decision")
        if decision not in ("approved", "changes", "rejected"):
            return Response({"detail": "decision: approved | changes | rejected"}, status=400)
        a.decision, a.comment, a.decided_at = decision, str(request.data.get("comment", ""))[:2000], timezone.now()
        a.save()
        c = a.contract
        if decision != "approved":
            c.status = "draft"
        elif not c.approvals.exclude(decision="approved").exists():
            c.status = "approved"
        else:
            nxt = c.approvals.filter(decision="pending").order_by("step").first()
            if nxt and nxt.approver.user:
                from app.services.dispatch import notify
                notify(nxt.approver.user, "system", "Shartnoma kelishuvi navbatingizda", c.title)
        c.save(update_fields=["status"])
        audit("org.approval", a, f"Kelishuv: {decision}")
        return Response(ContractSerializer(c).data)


class DashboardView(APIView):
    """AI-21: portfel bo'yicha muddatlar, yangilanish, xatar xaritasi; qaror — kompaniyada."""

    def get(self, request):
        m = membership(request.user)
        today = timezone.localdate()
        contracts = list(m.org.contracts.all())
        renewals, expiring, risk = [], [], {"high": 0, "medium": 0, "low": 0, "unknown": 0}
        for c in contracts:
            risk[c.risk_level or "unknown"] = risk.get(c.risk_level or "unknown", 0) + 1
            if c.end_date:
                notice_day = c.end_date - timedelta(days=c.notice_days)
                if c.auto_renewal and today <= notice_day <= today + timedelta(days=45):
                    renewals.append({"id": c.id, "title": c.title, "notice_by": notice_day,
                                     "message": f"Avtomatik uzaytirishdan voz kechish muddati: {notice_day:%d.%m.%Y}"})
                if today <= c.end_date <= today + timedelta(days=60):
                    expiring.append({"id": c.id, "title": c.title, "end_date": c.end_date,
                                     "days_left": (c.end_date - today).days})
        upcoming = ContractObligation.objects.filter(contract__org=m.org, status="open", due_date__isnull=False,
                                                     due_date__lte=today + timedelta(days=30)).select_related("contract")
        ContractObligation.objects.filter(contract__org=m.org, status="open", due_date__lt=today).update(status="overdue")
        gateway.record("AI-21", user=request.user, input_text=f"[org {m.org_id}]",
                       output={"contracts": len(contracts), "renewals": len(renewals)})
        return Response({"org": m.org.name, "contracts": len(contracts),
                         "by_status": {s: sum(c.status == s for c in contracts) for s, _ in Contract.STATUS},
                         "risk_map": risk, "renewals": renewals, "expiring": expiring,
                         "obligations_30d": [{"id": o.id, "contract": o.contract.title, "action": o.action,
                                              "due_date": o.due_date, "amount": o.amount, "status": o.status} for o in upcoming],
                         "pending_my_approval": Approval.objects.filter(approver=m, decision="pending").count(),
                         "note": "Monitoring tavsiyaviy; qaror kompaniya tomonidan qabul qilinadi."})


class HoursView(APIView):
    def get(self, request):
        m = membership(request.user)
        return Response([{"id": h.id, "lawyer": h.provider.user.display_name, "hours_total": h.hours_total,
                          "hours_used": h.hours_used, "period_end": h.period_end}
                         for h in m.org.hours_packages.select_related("provider__user")])

    def post(self, request):
        from app.models.marketplace import ProviderProfile
        m = membership(request.user, ("admin",))
        prov = ProviderProfile.objects.filter(pk=request.data.get("provider"), status="verified").first()
        if prov is None:
            return Response({"detail": "Advokat topilmadi"}, status=400)
        today = timezone.localdate()
        h = HoursPackage.objects.create(org=m.org, provider=prov, hours_total=int(request.data.get("hours", 10)),
                                        period_start=today, period_end=today + timedelta(days=30))
        return Response({"id": h.id}, status=201)
