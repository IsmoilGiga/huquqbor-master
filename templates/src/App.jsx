import { useMemo } from "react";
import { BrowserRouter, Navigate, Outlet, Route, Routes, useLocation } from "react-router-dom";
import { AuthProvider, useAuth } from "./lib/auth";
import { CURRENT, I18nCtx } from "./lib/i18n";
import { ToastProvider, Loading } from "./components/ui";
import { AppShell, PublicLayout, homeFor } from "./components/Shell";
import Landing from "./pages/public/Landing";
import Login from "./pages/public/Login";
import { LawyerProfile, LawyersCatalog } from "./pages/public/Lawyers";
import { EmergencyPage, LegalAidPage, NotFound, OneIdPage, QualityPage, CardCheckout } from "./pages/public/Misc";
import Navigator from "./pages/client/Navigator";
import { Compare, DocumentDetail, Documents, TemplateForm, Templates } from "./pages/client/Docs";
import { BookingDetail, Bookings, CalendarPage, CaseDetail, Cases, Home, Plans, Privacy, SettingsPage } from "./pages/client/Client";
import { Clients, Copilot, Formation, LawyerHome, LawyerPayments, LawyerProfileEdit, LawyerReviews, Packages, Requests, Schedule } from "./pages/lawyer/Lawyer";
import { AIOutputs, Audit, BizHome, Contracts, DisputesAdmin, Fraud, QAEvals, QAGolden, QALaw, QAQueue, QARules, QATemplates, Releases,
  ReviewsModeration, StaffHome, Team, Users, Verifications } from "./pages/staff/Staff";

function Guard({ roles }) {
  const { user, ready } = useAuth();
  const loc = useLocation();
  if (!ready) return <div style={{ padding: 40 }}><Loading rows={4} /></div>;
  if (!user) return <Navigate to={`/login?next=${encodeURIComponent(loc.pathname + loc.search)}`} replace />;
  if (roles && !roles.includes(user.role)) return <Navigate to={homeFor(user)} replace />;
  return <Outlet />;
}

function Wrap({ children }) { return <div className="wrap" style={{ padding: "32px 24px 64px" }}>{children}</div>; }

function Localized({ children }) {
  const { prefs } = useAuth();
  const value = useMemo(() => ({ lang: prefs.lang, script: prefs.script }), [prefs.lang, prefs.script]);
  CURRENT.lang = prefs.lang; CURRENT.script = prefs.script;
  return <I18nCtx.Provider value={value}>{children}</I18nCtx.Provider>;
}

const LAWYER = ["lawyer", "formation_admin"];
const STAFF = ["moderator", "admin"];

export default function App() {
  return (
    <AuthProvider>
      <Localized>
        <ToastProvider>
          <BrowserRouter>
            <Routes>
              <Route path="/login" element={<Login />} />
              <Route element={<PublicLayout />}>
                <Route path="/" element={<Landing />} />
                <Route path="/lawyers" element={<LawyersCatalog />} />
                <Route path="/lawyers/:id" element={<LawyerProfile />} />
                <Route path="/emergency" element={<EmergencyPage />} />
                <Route path="/quality" element={<QualityPage />} />
                <Route path="/legal-aid" element={<Wrap><LegalAidPage /></Wrap>} />
                <Route path="/templates" element={<Wrap><Templates /></Wrap>} />
                <Route path="/pay/:id" element={<CardCheckout />} />
                <Route path="/pay/sandbox/:id" element={<CardCheckout />} />
                <Route path="/oneid/sandbox" element={<OneIdPage />} />
                <Route path="/oneid/callback" element={<OneIdPage />} />
                <Route path="*" element={<NotFound />} />
              </Route>
              <Route element={<Guard />}>
                <Route element={<AppShell />}>
                  <Route path="/app" element={<Home />} />
                  <Route path="/app/navigator" element={<Navigator />} />
                  <Route path="/app/navigator/:id" element={<Navigator />} />
                  <Route path="/app/documents" element={<Documents />} />
                  <Route path="/app/documents/compare" element={<Compare />} />
                  <Route path="/app/documents/:id" element={<DocumentDetail />} />
                  <Route path="/app/templates" element={<Templates />} />
                  <Route path="/app/templates/:id" element={<TemplateForm />} />
                  <Route path="/app/lawyers" element={<LawyersCatalog />} />
                  <Route path="/app/lawyers/:id" element={<LawyerProfile />} />
                  <Route path="/app/bookings" element={<Bookings />} />
                  <Route path="/app/bookings/:id" element={<BookingDetail />} />
                  <Route path="/app/cases" element={<Cases />} />
                  <Route path="/app/cases/:id" element={<CaseDetail />} />
                  <Route path="/app/calendar" element={<CalendarPage />} />
                  <Route path="/app/legal-aid" element={<LegalAidPage />} />
                  <Route path="/app/privacy" element={<Privacy />} />
                  <Route path="/app/plans" element={<Plans />} />
                  <Route path="/app/settings" element={<SettingsPage />} />
                  <Route element={<Guard roles={LAWYER} />}>
                    <Route path="/lawyer" element={<LawyerHome />} />
                    <Route path="/lawyer/requests" element={<Requests />} />
                    <Route path="/lawyer/schedule" element={<Schedule />} />
                    <Route path="/lawyer/packages" element={<Packages />} />
                    <Route path="/lawyer/clients" element={<Clients />} />
                    <Route path="/lawyer/copilot" element={<Copilot />} />
                    <Route path="/lawyer/reviews" element={<LawyerReviews />} />
                    <Route path="/lawyer/payments" element={<LawyerPayments />} />
                    <Route path="/lawyer/profile" element={<LawyerProfileEdit />} />
                    <Route path="/lawyer/formation" element={<Formation />} />
                  </Route>
                  <Route element={<Guard roles={["business"]} />}>
                    <Route path="/business" element={<BizHome />} />
                    <Route path="/business/contracts" element={<Contracts />} />
                    <Route path="/business/team" element={<Team />} />
                  </Route>
                  <Route element={<Guard roles={STAFF} />}>
                    <Route path="/staff" element={<StaffHome />} />
                    <Route path="/staff/verifications" element={<Verifications />} />
                    <Route path="/staff/reviews" element={<ReviewsModeration />} />
                    <Route path="/staff/disputes" element={<DisputesAdmin />} />
                    <Route path="/staff/fraud" element={<Fraud />} />
                    <Route path="/staff/ai" element={<AIOutputs />} />
                    <Route path="/staff/users" element={<Users />} />
                    <Route path="/staff/audit" element={<Audit />} />
                    <Route path="/staff/releases" element={<Releases />} />
                  </Route>
                  <Route element={<Guard roles={["legal_qa", "admin"]} />}>
                    <Route path="/qa" element={<QAQueue />} />
                    <Route path="/qa/templates" element={<QATemplates />} />
                    <Route path="/qa/rules" element={<QARules />} />
                    <Route path="/qa/golden" element={<QAGolden />} />
                    <Route path="/qa/evals" element={<QAEvals />} />
                    <Route path="/qa/law" element={<QALaw />} />
                  </Route>
                </Route>
              </Route>
            </Routes>
          </BrowserRouter>
        </ToastProvider>
      </Localized>
    </AuthProvider>
  );
}
