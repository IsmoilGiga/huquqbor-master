import { useEffect, useState } from "react";
import { Link, Navigate, NavLink, Outlet, useLocation, useNavigate } from "react-router-dom";
import {
  Bell, BookOpenCheck, Briefcase, CalendarDays, ChartNoAxesColumn, ClipboardCheck, FileSearch, FileText, FolderKanban,
  Gavel, HandCoins, Home, LifeBuoy, LogOut, Menu, MessagesSquare, Scale, Settings, ShieldCheck, ShieldAlert, Siren,
  Sparkles, Star, UserRound, Users, Wallet, ListChecks, ScrollText, FlaskConical, Building2, Clock4, Library, X,
} from "lucide-react";
import { Logo } from "./brand";
import LanguagePicker from "./LanguagePicker";
import { useAuth, ROLE_LABEL } from "../lib/auth";
import { useT } from "../lib/i18n";
import { useApi } from "../lib/hooks";
import { post } from "../lib/api";
import { dt } from "../lib/format";

const CLIENT = [
  ["Asosiy", [["/app", "Bosh sahifa", Home, true], ["/app/navigator", "Savol berish", MessagesSquare], ["/app/documents", "Hujjatlar", FileSearch],
    ["/app/templates", "Shablonlar", FileText], ["/app/lawyers", "Advokatlar", Scale], ["/app/bookings", "Konsultatsiyalarim", Briefcase],
    ["/app/cases", "Ishlarim", FolderKanban], ["/app/calendar", "Kalendar", CalendarDays]]],
  ["Hisob", [["/app/legal-aid", "Bepul yordam", LifeBuoy], ["/app/plans", "Tariflar", Wallet], ["/app/settings", "Sozlamalar", Settings]]],
];
const LAWYER = [
  ["Kabinet", [["/lawyer", "Bugun", Home, true], ["/lawyer/requests", "So'rovlar", Briefcase], ["/lawyer/schedule", "Jadval", Clock4],
    ["/lawyer/clients", "Mijozlar", Users], ["/lawyer/copilot", "Yordamchi", Sparkles], ["/lawyer/reviews", "Sharhlar", Star],
    ["/lawyer/payments", "To'lovlar", HandCoins]]],
  ["Profil", [["/lawyer/profile", "Profil va tekshiruv", ShieldCheck], ["/lawyer/packages", "Xizmat paketlari", ListChecks],
    ["/app/navigator", "Huquqiy qidiruv", Library], ["/app/settings", "Sozlamalar", Settings]]],
];
const BUSINESS = [
  ["Biznes", [["/business", "Boshqaruv", ChartNoAxesColumn, true], ["/business/contracts", "Shartnomalar", ScrollText],
    ["/business/team", "Jamoa va soatlar", Users]]],
  ["Vositalar", [["/app/navigator", "Savol berish", MessagesSquare], ["/app/documents", "Hujjat tahlili", FileSearch],
    ["/app/templates", "Shablonlar", FileText], ["/app/lawyers", "Advokatlar", Scale], ["/app/calendar", "Kalendar", CalendarDays],
    ["/app/settings", "Sozlamalar", Settings]]],
];
const STAFF = [
  ["Nazorat", [["/staff", "Ko'rsatkichlar", ChartNoAxesColumn, true], ["/staff/verifications", "Advokat tekshiruvi", ShieldCheck],
    ["/staff/reviews", "Sharhlar", Star], ["/staff/disputes", "Nizolar", Gavel], ["/staff/fraud", "Firibgarlik", ShieldAlert]]],
  ["Tizim", [["/staff/ai", "AI loglari", Sparkles], ["/staff/users", "Foydalanuvchilar", UserRound], ["/staff/audit", "Audit", ClipboardCheck],
    ["/staff/releases", "Model relizlari", FlaskConical], ["/app/settings", "Sozlamalar", Settings]]],
];
const QA = [
  ["Legal QA", [["/qa", "Ko'rib chiqish navbati", ListChecks, true], ["/qa/templates", "Shablonlar", FileText],
    ["/qa/rules", "Muddat qoidalari", Clock4], ["/qa/golden", "Oltin to'plam", BookOpenCheck], ["/qa/evals", "Sifat baholash", FlaskConical],
    ["/qa/law", "Qonun importi", Library]]],
  ["Boshqa", [["/app/navigator", "Navigatorni sinash", MessagesSquare], ["/app/settings", "Sozlamalar", Settings]]],
];

export function navFor(user) {
  if (!user) return CLIENT;
  if (user.role === "lawyer" || user.role === "formation_admin") {
    const nav = LAWYER.map(([t, items]) => [t, [...items]]);
    if (user.role === "formation_admin") nav[0][1] = [["/lawyer/formation", "Tuzilma", Building2, true], ...nav[0][1].slice(1)];
    return nav;
  }
  if (user.role === "business") return BUSINESS;
  if (user.role === "legal_qa") return QA;
  if (user.role === "moderator") return [[STAFF[0][0], STAFF[0][1]], ["Tizim", [["/app/settings", "Sozlamalar", Settings]]]];
  if (user.role === "admin") return STAFF;
  return CLIENT;
}

function Notifications() {
  const t = useT();
  const [open, setOpen] = useState(false);
  const { data, reload } = useApi("/notifications/");
  useEffect(() => { const i = setInterval(reload, 60000); return () => clearInterval(i); }, [reload]);
  const markAll = async () => { await post("/notifications/", { read_all: true }).catch(() => {}); reload(); };
  return (
    <div style={{ position: "relative" }}>
      <button className="btn icon ghost bell" aria-label={t("Bildirishnomalar")} onClick={() => setOpen((o) => !o)}>
        <Bell />{data?.unread ? <span className="dot" /> : null}
      </button>
      {open && (
        <div className="panel" style={{ position: "absolute", right: 0, top: 46, width: 360, maxWidth: "88vw", boxShadow: "var(--shadow-pop)", zIndex: 30 }}>
          <div className="panel-head"><h3>{t("Bildirishnomalar")}</h3>
            {data?.unread ? <button className="btn sm ghost" onClick={markAll}>{t("Hammasini o'qildi qilish")}</button> : null}</div>
          <div className="list" style={{ maxHeight: 380, overflow: "auto" }}>
            {(data?.results || []).length === 0 && <p className="muted small" style={{ padding: 20 }}>{t("Hozircha xabar yo'q.")}</p>}
            {(data?.results || []).slice(0, 12).map((n) => (
              <div key={n.id} className="list-item" style={{ alignItems: "flex-start", opacity: n.read ? .7 : 1 }}>
                <div className="grow">
                  <div style={{ fontWeight: 600, fontSize: 14 }}>{t(n.title)}</div>
                  <div className="small muted">{t(n.body)}</div>
                  <div className="xs muted">{dt(n.created_at)}</div>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function AppShell() {
  const { user, signOut } = useAuth();
  const t = useT();
  const nav = navFor(user);
  const [open, setOpen] = useState(false);
  const [scrolled, setScrolled] = useState(false);
  const loc = useLocation();
  const go = useNavigate();
  useEffect(() => setOpen(false), [loc.pathname]);
  useEffect(() => {
    const f = () => setScrolled(window.scrollY > 4);
    window.addEventListener("scroll", f); return () => window.removeEventListener("scroll", f);
  }, []);
  const flat = nav.flatMap(([, items]) => items);
  const bottom = flat.slice(0, 5);
  return (
    <div className="app">
      <aside className={`side ${open ? "open" : ""}`} aria-label={t("Menyu")}>
        <div className="row between brand">
          <Link to={homeFor(user)} aria-label="HuquqBor"><Logo size={32} /></Link>
          <button className="btn icon ghost mobile-only" onClick={() => setOpen(false)} aria-label={t("Yopish")}><X /></button>
        </div>
        {nav.map(([title, items]) => (
          <div className="nav-group nav" key={title}>
            <div className="nav-title">{t(title)}</div>
            {items.map(([to, label, Icon, end]) => (
              <NavLink key={to} to={to} end={!!end}><Icon aria-hidden />{t(label)}</NavLink>
            ))}
          </div>
        ))}
        <div className="side-foot">
          <div className="panel" style={{ padding: 12 }}>
            <div style={{ fontWeight: 600, fontSize: 14 }}>{user?.display_name || user?.phone}</div>
            <div className="xs muted">{t(ROLE_LABEL[user?.role] || "")}{user?.plan && user.role === "client" ? ` · ${t(user.plan)}` : ""}</div>
            <button className="btn sm ghost" style={{ marginTop: 8, paddingLeft: 0 }} onClick={() => { signOut(); go("/"); }}>
              <LogOut />{t("Chiqish")}
            </button>
          </div>
        </div>
      </aside>
      {open && <div className="overlay mobile-only" style={{ zIndex: 35 }} onClick={() => setOpen(false)} />}
      <div className="main">
        <header className={`topbar ${scrolled ? "scrolled" : ""}`}>
          <button className="btn icon ghost mobile-only" onClick={() => setOpen(true)} aria-label={t("Menyu")}><Menu /></button>
          <div className="grow" />
          <LanguagePicker />
          <Link to="/emergency" className="sos" title={t("Shoshilinch yordam")}><Siren aria-hidden />112</Link>
          <Notifications />
        </header>
        <main className="content" id="main"><Outlet /></main>
      </div>
      <nav className="bottom-nav" aria-label={t("Asosiy")}>
        {bottom.map(([to, label, Icon, end]) => <NavLink key={to} to={to} end={!!end}><Icon aria-hidden />{t(label).split(" ")[0]}</NavLink>)}
      </nav>
    </div>
  );
}

export function PublicHeader() {
  const { user } = useAuth();
  const t = useT();
  return (
    <header className="pub-head">
      <div className="in">
        <Link to="/" aria-label="HuquqBor"><Logo size={34} /></Link>
        <nav>
          <Link to="/lawyers">{t("Advokatlar")}</Link>
          <Link to="/templates">{t("Shablonlar")}</Link>
          <Link to="/legal-aid">{t("Bepul yordam")}</Link>
          <Link to="/quality">{t("Sifat hisoboti")}</Link>
        </nav>
        <div className="grow" />
        <LanguagePicker />
        <Link to="/emergency" className="sos"><Siren aria-hidden />112</Link>
        {user ? <Link className="btn primary" to={homeFor(user)}>{t("Kabinet")}</Link> : <Link className="btn primary" to="/login">{t("Kirish")}</Link>}
      </div>
    </header>
  );
}

export function homeFor(user) {
  return { client: "/app", partner: "/app", business: "/business", lawyer: "/lawyer", formation_admin: "/lawyer/formation",
    moderator: "/staff", admin: "/staff", legal_qa: "/qa" }[user?.role] || "/app";
}

// Login qilgan foydalanuvchi ochiq saytning kabinetda ham bor sahifalarini ko'rmaydi: kabinetdagi nusxasiga o'tadi
function cabinetPath(path, user) {
  if (path === "/") return homeFor(user);
  if (path === "/templates" || path === "/legal-aid" || path === "/lawyers" || path.startsWith("/lawyers/")) return `/app${path}`;
  return null;
}

export function PublicLayout() {
  const { user, ready } = useAuth();
  const loc = useLocation();
  const to = ready && user ? cabinetPath(loc.pathname, user) : null;
  if (to) return <Navigate to={to + loc.search} replace />;
  // The directory keeps its footer inside the scrollable results.
  const directory = /^\/lawyers\/?$/i.test(loc.pathname);
  return (<><PublicHeader /><Outlet />{!directory && <Footer />}</>);
}

export function Footer() {
  const t = useT();
  return (
    <footer className="footer">
      <div className="wrap stack" style={{ "--gap": "14px" }}>
        <div className="row between top">
          <Logo size={28} />
          <div className="row" style={{ "--gap": "18px" }}>
            <Link to="/quality">{t("Sifat hisoboti")}</Link><Link to="/emergency">{t("Shoshilinch yordam")}</Link>
          </div>
        </div>
        <p style={{ maxWidth: "80ch" }}>{t("HuquqBor advokat o'rnini bosmaydi. Demo rejimida qonun matnlari namunaviy — rasmiysini Lex.uz da tekshiring.")}</p>
        <p className="xs">© 2026 HuquqBor</p>
      </div>
    </footer>
  );
}
