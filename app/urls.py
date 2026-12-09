"""API yo'llari (/api/v1/...). Har bir blok — bitta soha."""
from django.urls import path
from rest_framework_simplejwt.views import TokenRefreshView

from app.views import accounts as accounts_api
from app.views import backoffice as backoffice_api
from app.views import cases as cases_api
from app.views import documents as documents_api
from app.views import lawyer as marketplace_la
from app.views import legal as legal_api
from app.views import marketplace as marketplace_api
from app.views import navigator as navigator_api
from app.views import notifications as notifications_api
from app.views import org as org_api
from app.views import payments as payments_api

urlpatterns = []

# --- accounts ---
urlpatterns += [
    path("auth/otp/request/", accounts_api.OTPRequestView.as_view()),
    path("auth/otp/verify/", accounts_api.OTPVerifyView.as_view()),
    path("auth/2fa/verify/", accounts_api.MFAVerifyView.as_view()),
    path("auth/2fa/setup/", accounts_api.MFASetupView.as_view()),
    path("auth/2fa/enable/", accounts_api.MFAEnableView.as_view()),
    path("auth/oneid/start/", accounts_api.OneIDStartView.as_view()),
    path("auth/oneid/callback/", accounts_api.OneIDCallbackView.as_view()),
    path("auth/telegram/", accounts_api.TelegramLoginView.as_view()),
    path("auth/token/refresh/", TokenRefreshView.as_view()),
    path("auth/demo-accounts/", accounts_api.DemoAccountsView.as_view()),
    path("profile/", accounts_api.ProfileView.as_view()),
    path("consents/", accounts_api.ConsentListCreate.as_view()),
    path("consents/<int:pk>/", accounts_api.ConsentRevoke.as_view()),
    path("access-log/", accounts_api.AccessLogView.as_view()),
    path("audit/mine/", accounts_api.MyAuditView.as_view()),
    path("account/delete/", accounts_api.AccountDeleteView.as_view()),
    path("account/export/", accounts_api.DataExportView.as_view()),
]

# --- legal ---
urlpatterns += [
    path("legal-sources/search/", legal_api.SearchView.as_view()),
    path("legal-acts/", legal_api.ActsView.as_view()),
    path("legal-acts/<int:pk>/versions/", legal_api.ActVersionsView.as_view()),
    path("legal-articles/<int:pk>/", legal_api.ArticleView.as_view()),
    path("law-changes/", legal_api.LawChangesView.as_view()),
    path("subscriptions/law-changes/", legal_api.LawSubscriptionsView.as_view()),
    path("subscriptions/law-changes/<int:pk>/", legal_api.LawSubscriptionDelete.as_view()),
]

# --- navigator ---
urlpatterns += [
    path("navigator/triage/", navigator_api.TriageView.as_view()),
    path("ai/legal-questions/", navigator_api.LegalQuestionView.as_view()),
    path("ai/answers/<int:pk>/citations/", navigator_api.AnswerCitationsView.as_view()),
    path("ai/answers/<int:pk>/feedback/", navigator_api.AnswerFeedbackView.as_view()),
    path("ai/answers/<int:pk>/approve/", navigator_api.ApproveAnswerView.as_view()),
    path("ai/voice/", navigator_api.VoiceView.as_view()),
    path("conversations/", navigator_api.ConversationListView.as_view()),
    path("conversations/<int:pk>/", navigator_api.ConversationDetailView.as_view()),
    path("emergency/", navigator_api.EmergencyView.as_view()),
    path("legal-aid/check/", navigator_api.LegalAidView.as_view()),
    path("pro-bono/", navigator_api.ProBonoView.as_view()),
]

# --- documents ---
urlpatterns += [
    path("documents/", documents_api.DocumentListView.as_view()),
    path("documents/upload/", documents_api.UploadView.as_view()),
    path("documents/upload/<str:token>/", documents_api.PresignedUploadView.as_view()),
    path("documents/compare/", documents_api.CompareView.as_view()),
    path("documents/generate/", documents_api.GenerateView.as_view()),
    path("documents/generated/", documents_api.GeneratedListView.as_view()),
    path("documents/generated/<int:pk>/export/", documents_api.GeneratedExportView.as_view()),
    path("documents/<int:pk>/", documents_api.DocumentDetailView.as_view()),
    path("documents/<int:pk>/link/", documents_api.FileLinkView.as_view()),
    path("documents/<int:pk>/analyze/", documents_api.AnalyzeView.as_view()),
    path("documents/<int:pk>/analysis/", documents_api.AnalysisView.as_view()),
    path("documents/<int:pk>/send-report/", documents_api.SendReportView.as_view()),
    path("documents/<int:pk>/obligations/<int:oid>/calendar/", documents_api.ObligationCalendarView.as_view()),
    path("files/<str:token>/", documents_api.FileDownloadView.as_view()),
    path("templates/", documents_api.TemplateListView.as_view()),
    path("templates/<int:pk>/", documents_api.TemplateDetailView.as_view()),
]

# --- marketplace ---
urlpatterns += [
    path("providers/", marketplace_api.ProvidersView.as_view()),
    path("providers/price-guide/", marketplace_api.PriceGuideView.as_view()),
    path("providers/<int:pk>/", marketplace_api.ProviderDetailView.as_view()),
    path("providers/<int:pk>/packages/", marketplace_api.ProviderPackagesView.as_view()),
    path("providers/<int:pk>/slots/", marketplace_api.ProviderSlotsView.as_view()),
    path("bookings/", marketplace_api.BookingsView.as_view()),
    path("bookings/<int:pk>/", marketplace_api.BookingDetailView.as_view()),
    path("bookings/<int:pk>/intake-brief/", marketplace_api.IntakeBriefView.as_view()),
    path("bookings/<int:pk>/intake-brief/share/", marketplace_api.IntakeBriefShareView.as_view()),
    path("bookings/<int:pk>/messages/", marketplace_api.ChatView.as_view()),
    path("bookings/<int:pk>/agreement/", marketplace_api.AgreementView.as_view()),
    path("bookings/<int:pk>/power-of-attorney/", marketplace_api.PowerOfAttorneyView.as_view()),
    path("bookings/<int:pk>/<str:action>/", marketplace_api.BookingActionView.as_view()),
    path("consultations/<int:pk>/summary/", marketplace_api.SummaryView.as_view()),
    path("consultations/<int:pk>/summary/draft/", marketplace_la.SummaryDraftView.as_view()),
    path("consultations/<int:pk>/summary/approve/", marketplace_la.SummaryApproveView.as_view()),
    path("consultations/<int:pk>/reviews/", marketplace_api.ReviewCreateView.as_view()),
    path("lawyer/dashboard/", marketplace_la.DashboardView.as_view()),
    path("lawyer/requests/", marketplace_la.RequestsView.as_view()),
    path("lawyer/requests/<int:pk>/<str:decision>/", marketplace_la.RequestDecisionView.as_view()),
    path("providers/<int:pk>/portrait/", marketplace_api.provider_portrait),
    path("lawyer/profile/portrait/", marketplace_la.PortraitView.as_view()),
    path("lawyer/profile/", marketplace_la.ProfileView.as_view()),
    path("lawyer/profile/submit/", marketplace_la.SubmitVerificationView.as_view()),
    path("lawyer/oferta/", marketplace_la.OfertaView.as_view()),
    path("lawyer/packages/", marketplace_la.PackagesView.as_view()),
    path("lawyer/packages/<int:pk>/", marketplace_la.PackagesView.as_view()),
    path("lawyer/schedule/", marketplace_la.ScheduleView.as_view()),
    path("lawyer/slots/<int:pk>/<str:action>/", marketplace_la.SlotView.as_view()),
    path("lawyer/clients/", marketplace_la.ClientsView.as_view()),
    path("lawyer/tasks/", marketplace_la.CRMTaskView.as_view()),
    path("lawyer/tasks/<int:pk>/", marketplace_la.CRMTaskView.as_view()),
    path("lawyer/copilot/", marketplace_la.CopilotView.as_view()),
    path("lawyer/reviews/", marketplace_la.ReviewsView.as_view()),
    path("lawyer/reviews/<int:pk>/reply/", marketplace_la.ReviewReplyView.as_view()),
    path("lawyer/payments/", marketplace_la.PaymentsReportView.as_view()),
    path("lawyer/promotions/", marketplace_la.PromotionsView.as_view()),
    path("formation/", marketplace_la.FormationView.as_view()),
]

# --- cases ---
urlpatterns += [
    path("cases/", cases_api.CasesView.as_view()),
    path("cases/<int:pk>/", cases_api.CaseDetailView.as_view()),
    path("cases/<int:pk>/tasks/", cases_api.CaseTasksView.as_view()),
    path("cases/<int:pk>/events/", cases_api.CaseEventsView.as_view()),
    path("cases/<int:pk>/timeline/", cases_api.TimelineView.as_view()),
    path("cases/<int:pk>/hearings/", cases_api.HearingView.as_view()),
    path("cases/<int:pk>/deadlines/calculate/", cases_api.CalculateView.as_view()),
    path("deadlines/calculate/", cases_api.CalculateView.as_view()),
    path("deadlines/<int:pk>/", cases_api.DeadlineDoneView.as_view()),
    path("deadline-rules/", cases_api.RulesView.as_view()),
    path("calendar/", cases_api.CalendarView.as_view()),
]

# --- payments ---
urlpatterns += [
    path("payments/", payments_api.PaymentsView.as_view()),
    path("payments/<int:pk>/", payments_api.PaymentDetailView.as_view()),
    path("payments/<int:pk>/demo/sms/<str:message_id>/", payments_api.DemoSMSView.as_view()),
    path("payments/<int:pk>/demo/", payments_api.DemoCheckoutView.as_view()),
    path("payments/<int:pk>/checkout/", payments_api.CheckoutView.as_view()),
    path("payments/<int:pk>/sync/", payments_api.SyncPaymentView.as_view()),
    path("payments/webhook/<str:provider>/", payments_api.webhook),
    path("refunds/", payments_api.RefundsView.as_view()),
    path("disputes/", payments_api.DisputesView.as_view()),
    path("plans/", payments_api.PlansView.as_view()),
    path("subscriptions/", payments_api.SubscribeView.as_view()),
    path("subscriptions/mine/", payments_api.MySubscriptionsView.as_view()),
]

# --- org ---
urlpatterns += [
    path("org/", org_api.OrgView.as_view()),
    path("org/members/", org_api.MembersView.as_view()),
    path("org/contracts/", org_api.ContractsView.as_view()),
    path("org/contracts/<int:pk>/", org_api.ContractDetailView.as_view()),
    path("org/contracts/<int:pk>/obligations/", org_api.ObligationsView.as_view()),
    path("org/contracts/<int:pk>/approvals/", org_api.ApprovalsView.as_view()),
    path("org/dashboard/", org_api.DashboardView.as_view()),
    path("org/hours/", org_api.HoursView.as_view()),
]

# --- notifications ---
urlpatterns += [path("notifications/", notifications_api.NotificationsView.as_view())]

# --- backoffice ---
urlpatterns += [
    path("admin/verifications/", backoffice_api.VerificationsView.as_view()),
    path("admin/verifications/<int:pk>/decision/", backoffice_api.VerificationDecisionView.as_view()),
    path("admin/reviews/", backoffice_api.ReviewsModerationView.as_view()),
    path("admin/reviews/<int:pk>/decision/", backoffice_api.ReviewsModerationView.as_view()),
    path("admin/disputes/", backoffice_api.DisputesAdminView.as_view()),
    path("admin/disputes/<int:pk>/decision/", backoffice_api.DisputesAdminView.as_view()),
    path("admin/fraud/", backoffice_api.FraudView.as_view()),
    path("admin/fraud/<int:pk>/", backoffice_api.FraudView.as_view()),
    path("admin/audit/", backoffice_api.AuditView.as_view()),
    path("admin/users/", backoffice_api.UsersAdminView.as_view()),
    path("admin/stats/", backoffice_api.StatsView.as_view()),
    path("admin/ai-outputs/", backoffice_api.AIOutputsView.as_view()),
    path("admin/releases/", backoffice_api.ReleasesView.as_view()),
    path("qa/templates/", backoffice_api.QATemplatesView.as_view()),
    path("qa/templates/versions/<int:pk>/approve/", backoffice_api.QATemplateApproveView.as_view()),
    path("qa/deadline-rules/", backoffice_api.QARulesView.as_view()),
    path("qa/deadline-rules/versions/<int:pk>/approve/", backoffice_api.QARuleApproveView.as_view()),
    path("qa/policies/", backoffice_api.QAPoliciesView.as_view()),
    path("qa/golden/", backoffice_api.GoldenView.as_view()),
    path("qa/eval-runs/", backoffice_api.EvalRunsView.as_view()),
    path("qa/review-queue/", backoffice_api.ReviewQueueView.as_view()),
    path("qa/law-import/", backoffice_api.LawImportView.as_view()),
    path("quality/", backoffice_api.QualityView.as_view()),
]
