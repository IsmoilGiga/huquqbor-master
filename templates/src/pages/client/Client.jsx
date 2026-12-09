import LawyerAvatar from "../../components/LawyerAvatar";
import { useMemo, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import {
  BadgeCheck, CalendarClock, CalendarPlus, ChevronLeft, ChevronRight, Download, FileSearch, FolderKanban, Gavel, KeyRound,
  MessagesSquare, Plus, Scale, Send, ShieldCheck, Star, Trash2, Video,
} from "lucide-react";
import { Stamp } from "../../components/brand";
import { Badge, Button, Empty, ErrorBox, Field, Loading, Modal, Note, PageHead, Panel, Seg, Tabs, useAsync } from "../../components/ui";
import { api, del, get, patch, post, put } from "../../lib/api";
import { useApi } from "../../lib/hooks";
import LanguagePicker from "../../components/LanguagePicker";
import { useAuth } from "../../lib/auth";
import { useT } from "../../lib/i18n";
import { AREAS, MODES, MONTHS, d, daysLeft, dt, hm, money, tashkentDayKey } from "../../lib/format";

export function Home() {
  const t = useT();
  const go = useNavigate();
  const { user } = useAuth();
  const [q, setQ] = useState("");
  const cal = useApi("/calendar/");
  const bookings = useApi("/bookings/?active=1");
  const cases = useApi("/cases/");
  const upcoming = (cal.data || []).filter((e) => !e.done && e.days_left >= 0).slice(0, 4);
  return (
    <div className="stack" style={{ "--gap": "24px" }}>
      <div>
        <h1>{t("Assalomu alaykum")}, {(user?.display_name || "").split(" ")[0]}</h1>
      </div>
      <form className="askbox" style={{ marginTop: 0 }} onSubmit={(e) => { e.preventDefault(); if (q.trim().length > 2) go(`/app/navigator?q=${encodeURIComponent(q)}`); }}>
        <textarea rows={2} value={q} onChange={(e) => setQ(e.target.value)} placeholder={t("Vaziyatingizni yozing…")} aria-label={t("Savol")} style={{ minHeight: 64 }} />
        <div className="bar"><span className="grow" />
          <Button variant="primary" disabled={q.trim().length < 3}>{t("Javob olish")}</Button></div>
      </form>
      <div className="grid g2" style={{ "--gap": "20px", alignItems: "start" }}>
        <Panel title={t("Yaqin muddatlar")} action={<Link to="/app/calendar" className="small">{t("Kalendar")}</Link>}>
          {cal.loading && <Loading />}
          {cal.data && upcoming.length === 0 && <Empty icon={CalendarClock} title={t("Muddat yo'q")}>{t("Muddat kalkulyatori yoki hujjat tahlilidan qo'shing.")}</Empty>}
          <div className="list">{upcoming.map((e) => (
            <div key={e.id} className="list-item">
              <div style={{ textAlign: "center", minWidth: 52 }}><div className="serif" style={{ fontSize: 24, fontWeight: 700, lineHeight: 1, color: e.days_left <= 3 ? "var(--danger)" : "var(--ink)" }}>{e.days_left}</div><div className="xs muted">{t("kun")}</div></div>
              <div className="grow"><div style={{ fontWeight: 500 }}>{e.title}</div><div className="xs muted">{d(e.date)}{e.time ? ` ${e.time.slice(0, 5)}` : ""}{e.estimated ? ` · ${t("taxminiy")}` : ""}</div></div>
              {e.type === "hearing" && <Badge tone="solid" icon={Gavel}>{t("Majlis")}</Badge>}
            </div>
          ))}</div>
        </Panel>
        <div className="stack">
          <Panel title={t("Faol konsultatsiyalar")} action={<Link to="/app/bookings" className="small">{t("Hammasi")}</Link>}>
            {(bookings.data || []).length === 0 && <p className="small muted" style={{ padding: 20 }}>{t("Faol bron yo'q.")}</p>}
            <div className="list">{(bookings.data || []).slice(0, 3).map((b) => (
              <Link key={b.id} to={`/app/bookings/${b.id}`} className="list-item">
                <LawyerAvatar provider={b.provider} size={42} />
                <div className="grow"><div style={{ fontWeight: 500 }}>{t(b.provider.name)}</div><div className="xs muted">{d(b.slot.start)} {hm(b.slot.start)}</div></div>
                <Badge tone="blue">{t(b.status_label)}</Badge>
              </Link>
            ))}</div>
          </Panel>
          <Panel title={t("Ishlarim")} action={<Link to="/app/cases" className="small">{t("Hammasi")}</Link>}>
            <div className="list">{(cases.data || []).slice(0, 3).map((c) => (
              <Link key={c.id} to={`/app/cases/${c.id}`} className="list-item"><FolderKanban size={18} color="var(--ink-3)" />
                <div className="grow">{t(c.title)}<div className="xs muted">{t(AREAS[c.area] || c.area)} · {c.counts.tasks_open} {t("ochiq vazifa")}</div></div></Link>
            ))}</div>
            {(cases.data || []).length === 0 && <p className="small muted" style={{ padding: 20 }}>{t("Hali ish ochilmagan.")}</p>}
          </Panel>
        </div>
      </div>
    </div>
  );
}

const FLOW = ["held", "confirmed", "accepted", "completed", "finalized"];
const FLOW_LABEL = { held: "Ushlandi", confirmed: "To'landi", accepted: "Advokat qabul qildi", completed: "Bo'lib o'tdi", finalized: "Yakunlandi" };

export function Bookings() {
  const t = useT();
  const { data, loading, error } = useApi("/bookings/");
  return (
    <div className="stack">
      <PageHead title={t("Konsultatsiyalarim")} action={<Link to="/app/lawyers" className="btn primary"><Plus />{t("Advokat topish")}</Link>} />
      <ErrorBox error={error} />
      <Panel>
        {loading && <Loading />}
        {data && data.length === 0 && <Empty icon={Scale} title={t("Hali bron yo'q")} action={<Link to="/app/lawyers" className="btn primary">{t("Advokat tanlash")}</Link>}>{t("Advokat bilan video, telefon yoki chatda maslahat oling.")}</Empty>}
        <div className="list">{(data || []).map((b) => (
          <div key={b.id} className="list-item">
            <Link className="row grow" to={`/app/bookings/${b.id}`}>
            <LawyerAvatar provider={b.provider} />
            <div className="grow"><div style={{ fontWeight: 600 }}>{t(b.provider.name)}</div>
              <div className="small muted">{t(b.package.title)} · {d(b.slot.start)} {hm(b.slot.start)} · {money(b.price)}</div></div>
            <Badge tone={b.status === "cancelled" ? "danger" : ["completed", "finalized"].includes(b.status) ? "ok" : "blue"}>{t(b.status_label)}</Badge>
            </Link>
            {b.meeting_url?.startsWith("https://meet.google.com/") && ["accepted", "reminded"].includes(b.status) && <a className="btn sm" href={b.meeting_url} target="_blank" rel="noreferrer"><Video />Google Meet</a>}
          </div>
        ))}</div>
      </Panel>
    </div>
  );
}

export function BookingDetail() {
  const t = useT();
  const { id } = useParams();
  const { user } = useAuth();
  const { data: b, loading, reload } = useApi(`/bookings/${id}/`);
  const chat = useApi(b && ["accepted", "reminded", "completed", "finalized"].includes(b.status) ? `/bookings/${id}/messages/` : null, [b?.status]);
  const summary = useApi(b?.summary_approved ? `/consultations/${id}/summary/` : null, [b?.summary_approved]);
  const docs = useApi("/documents/");
  const [busy, run] = useAsync();
  const [msg, setMsg] = useState("");
  const [share, setShare] = useState(false);
  const [files, setFiles] = useState([]);
  const [rev, setRev] = useState({ score: 5, text: "" });
  const [cancel, setCancel] = useState(false);
  const [dispute, setDispute] = useState(false);
  const [disp, setDisp] = useState({ reason: "no_show", description: "" });
  if (loading || !b) return <Loading rows={6} />;
  const idx = FLOW.indexOf(b.status);
  const act = (a, body = {}, ok) => run(async () => { await post(`/bookings/${id}/${a}/`, body); await reload(); }, ok);
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <Link to="/app/bookings" className="small row" style={{ "--gap": "4px" }}><ChevronLeft size={16} />{t("Konsultatsiyalarim")}</Link>
      <div className="row between top">
        <div className="row" style={{ "--gap": "14px" }}>
          <LawyerAvatar provider={b.provider} size={68} />
          <div><h2>{t(b.provider.name)}</h2><div className="muted small">{t(b.package.title)} · {t(MODES[b.mode] || b.mode)} · {money(b.price)}</div></div>
        </div>
        <Badge tone={b.status === "cancelled" ? "danger" : "blue"}>{t(b.status_label)}</Badge>
      </div>
      {b.status !== "cancelled" && <div className="status-steps">{FLOW.map((s, i) => <div key={s} className={`s ${i < idx ? "done" : i === idx ? "cur" : ""}`}>{t(FLOW_LABEL[s])}</div>)}</div>}
      {b.status === "cancelled" && <Note tone="danger">{t("Bekor qilingan")}: {b.cancel_reason || t(b.cancelled_by)}. {b.payment?.refunded ? `${t("Qaytarildi")}: ${money(b.payment.refunded)}` : ""}</Note>}
      <div className="doc-view">
        <div className="stack">
          <Panel pad>
            <div className="grid g2" style={{ "--gap": "14px" }}>
              <div><div className="xs muted">{t("Vaqt")}</div><b>{dt(b.slot.start)}</b></div>
              <div><div className="xs muted">{t("To'lov")}</div><b>{b.payment ? t(b.payment.status_label || b.payment.status) : "—"}</b></div>
              {b.lawyer_deadline_at && b.status === "confirmed" && <div><div className="xs muted">{t("Advokat javob berishi kerak")}</div><b>{hm(b.lawyer_deadline_at)} {t("gacha")}</b></div>}
              {b.counterparty && <div><div className="xs muted">{t("Qarshi taraf")}</div><b>{b.counterparty}</b></div>}
            </div>
            <div className="row" style={{ marginTop: 16 }}>
              {b.status === "held" && <Button variant="primary" loading={busy} onClick={() => run(async () => { const r = await post(`/bookings/${id}/confirm/`); window.location.href = r.payment.checkout_url; })}>{t("Tasdiqlash va to'lash")}</Button>}
              {(b.payment?.status === "failed" || (b.payment?.provider === "sandbox" && b.payment?.status === "pending" && !b.payment.checkout_url)) && b.status === "confirmed" && <Button variant="primary" loading={busy} onClick={() => run(async () => {
                const next = await post("/payments/", { booking: b.id }, { idem: true });
                window.location.assign(next.checkout_url);
              })}>{t("Qayta to‘lash")}</Button>}
              {b.payment?.status === "pending" && b.payment?.checkout_url && <a className="btn primary" href={b.payment.checkout_url}>{t("To'lovni yakunlash")}</a>}
              {b.meeting_url && ["accepted", "reminded"].includes(b.status) && <a className="btn primary" href={b.meeting_url} target="_blank" rel="noreferrer"><Video />{b.meeting_url.startsWith("https://meet.google.com/") ? "Google Meet" : t("Video uchrashuvga kirish")}</a>}
              {["accepted", "reminded", "confirmed"].includes(b.status) && <Button icon={Send} onClick={() => setShare(true)}>{t("Brief va fayllarni ulashish")}</Button>}
              {["held", "confirmed", "accepted", "reminded"].includes(b.status) && <Button variant="danger-outline" onClick={() => setCancel(true)}>{t("Bekor qilish")}</Button>}
              {["completed", "finalized"].includes(b.status) && <Button variant="ghost" onClick={() => setDispute(true)}>{t("Nizo ochish")}</Button>}
            </div>
            <p className="xs muted" style={{ marginTop: 12 }}>{t(b.cancellation_policy?.text)}</p>
          </Panel>
          {b.agreement && <Agreement id={id} a={b.agreement} reload={reload} />}
          {chat.data && (
            <Panel title={t("Advokat bilan yozishma")}>
              <div className="panel-body stack" style={{ "--gap": "10px", maxHeight: 360, overflow: "auto" }}>
                {chat.data.length === 0 && <p className="small muted">{t("Xabar yo'q.")}</p>}
                {chat.data.map((m) => <div key={m.id} className={m.mine ? "bubble-user" : "answer"} style={{ padding: "10px 14px", maxWidth: "80%", alignSelf: m.mine ? "flex-end" : "flex-start" }}>
                  <div className="xs" style={{ opacity: .7 }}>{m.sender} · {hm(m.created_at)}</div>{m.text}</div>)}
              </div>
              <form className="panel-body row" style={{ borderTop: "1px solid var(--rule)" }} onSubmit={(e) => { e.preventDefault(); run(async () => { await post(`/bookings/${id}/messages/`, { text: msg }); setMsg(""); chat.reload(); }); }}>
                <input className="input grow" value={msg} onChange={(e) => setMsg(e.target.value)} placeholder={t("Xabar yozing…")} />
                <Button variant="primary" disabled={!msg.trim()}>{t("Yuborish")}</Button>
              </form>
            </Panel>
          )}
        </div>
        <div className="stack">
          {summary.data && (
            <Panel pad style={{ position: "relative" }}>
              <Stamp size={86} top="ADVOKAT TASDIQLADI" bottom="XULOSA" center="✓" style={{ position: "absolute", right: 12, top: -14, transform: "rotate(-8deg)" }} />
              <h3>{t("Konsultatsiya xulosasi")}</h3>
              <p className="xs muted" style={{ margin: "4px 0 12px" }}>{t(summary.data.badge)}</p>
              <p style={{ whiteSpace: "pre-wrap" }}>{summary.data.text}</p>
              {summary.data.action_plan?.length > 0 && <><div className="small" style={{ fontWeight: 600, marginTop: 12 }}>{t("Harakat rejasi")}</div>
                <ol className="small" style={{ paddingLeft: 18 }}>{summary.data.action_plan.map((a, i) => <li key={i}>{a.title || a}</li>)}</ol></>}
              {b.case_id && <Link to={`/app/cases/${b.case_id}`} className="btn sm" style={{ marginTop: 8 }}>{t("Ish sahifasi")}</Link>}
            </Panel>
          )}
          {b.has_summary && !b.summary_approved && <Note>{t("Advokat xulosani tayyorlamoqda. U tasdiqlagandan keyin shu yerda ko'rinadi.")}</Note>}
          {b.can_review && (
            <Panel pad className="stack">
              <h3>{t("Sharh qoldiring")}</h3>
              <div className="row" style={{ "--gap": "4px" }}>{[1, 2, 3, 4, 5].map((s) => <button key={s} className="btn icon ghost" aria-label={`${s}`} onClick={() => setRev({ ...rev, score: s })}><Star fill={s <= rev.score ? "#F2B632" : "none"} color="#F2B632" /></button>)}</div>
              <textarea className="textarea" value={rev.text} onChange={(e) => setRev({ ...rev, text: e.target.value })} placeholder={t("Nima yoqdi, nima yaxshilansa bo'ladi?")} />
              <Button variant="primary" loading={busy} onClick={() => run(async () => { await post(`/consultations/${id}/reviews/`, rev); reload(); }, t("Sharh moderatsiyaga yuborildi"))}>{t("Yuborish")}</Button>
            </Panel>
          )}
          {b.review && <Panel pad><div className="small muted">{t("Sizning sharhingiz")} · {b.review.status === "published" ? t("e'lon qilingan") : t("moderatsiyada")}</div><b>{"★".repeat(b.review.score)}</b><p>{b.review.text}</p></Panel>}
        </div>
      </div>

      <Modal open={share} onClose={() => setShare(false)} title={t("Advokatga ulashish")}>
        <div className="stack">
          <p className="small muted">{t("Advokat faqat belgilangan fayllarni ko'radi.")}</p>
          {(docs.data?.results || []).map((x) => (
            <label key={x.id} className="check"><input type="checkbox" checked={files.includes(x.id)} onChange={(e) => setFiles(e.target.checked ? [...files, x.id] : files.filter((f) => f !== x.id))} />{x.title}</label>
          ))}
          {(docs.data?.results || []).length === 0 && <p className="small">{t("Hujjat yo'q.")} <Link to="/app/documents">{t("Yuklash")}</Link></p>}
          <Button variant="primary" loading={busy} onClick={() => run(async () => { await post(`/bookings/${id}/intake-brief/share/`, { file_ids: files, include_brief: true }); setShare(false); reload(); }, t("Ulashildi"))}>{t("Rozilik berish va ulashish")}</Button>
        </div>
      </Modal>
      <Modal open={cancel} onClose={() => setCancel(false)} title={t("Bronni bekor qilish")}>
        <div className="stack"><p>{t(b.cancellation_policy?.text)}</p>
          <div className="row" style={{ justifyContent: "flex-end" }}><Button onClick={() => setCancel(false)}>{t("Orqaga")}</Button>
            <Button variant="danger" loading={busy} onClick={() => { setCancel(false); act("cancel", { reason: "Mijoz bekor qildi" }, t("Bekor qilindi")); }}>{t("Bekor qilish")}</Button></div></div>
      </Modal>
      <Modal open={dispute} onClose={() => setDispute(false)} title={t("Nizo ochish")}>
        <div className="stack">
          <Field label={t("Sabab")}><select className="select" value={disp.reason} onChange={(e) => setDisp({ ...disp, reason: e.target.value })}>
            <option value="no_show">{t("Advokat kelmadi")}</option><option value="quality">{t("Xizmat sifati")}</option><option value="scope">{t("Paket bajarilmadi")}</option><option value="other">{t("Boshqa")}</option></select></Field>
          <textarea className="textarea" value={disp.description} onChange={(e) => setDisp({ ...disp, description: e.target.value })} placeholder={t("Nima bo'ldi?")} />
          <Button variant="primary" loading={busy} onClick={() => { setDispute(false); act("dispute", disp, t("Nizo ochildi — 3 ish kunida ko'rib chiqiladi")); }}>{t("Yuborish")}</Button>
        </div>
      </Modal>
    </div>
  );
}

function Agreement({ id, a, reload }) {
  const t = useT();
  const [open, setOpen] = useState(false);
  const full = useApi(open ? `/bookings/${id}/agreement/` : null, [open]);
  const [busy, run] = useAsync();
  return (
    <Panel pad>
      <div className="row between"><div><b>{t("Yuridik yordam shartnomasi")}</b><div className="xs muted">{a.status === "accepted" ? `${t("Qabul qilindi")} ${d(a.accepted_at)}` : t("Qabul qilish kutilmoqda")}</div></div>
        <Button size="sm" onClick={() => setOpen(true)}>{t("Ko'rish")}</Button></div>
      <Modal open={open} onClose={() => setOpen(false)} title={t("Yuridik yordam shartnomasi")} wide>
        <pre className="paper-text" style={{ border: "1px solid var(--rule)", borderRadius: 12 }}>{full.data?.text}</pre>
        {a.status !== "accepted" && <div className="row" style={{ justifyContent: "flex-end", marginTop: 12 }}>
          <Button variant="primary" icon={KeyRound} loading={busy} onClick={() => run(async () => { await post(`/bookings/${id}/agreement/`, { via: "eimzo" }); setOpen(false); reload(); }, t("Shartnoma qabul qilindi"))}>{t("E-IMZO bilan qabul qilish (sinov)")}</Button></div>}
      </Modal>
    </Panel>
  );
}

export function Cases() {
  const t = useT();
  const { data, loading, reload } = useApi("/cases/");
  const [open, setOpen] = useState(false);
  const [f, setF] = useState({ title: "", area: "labor", description: "" });
  const [busy, run] = useAsync();
  return (
    <div className="stack">
      <PageHead title={t("Ishlarim")} action={<Button variant="primary" icon={Plus} onClick={() => setOpen(true)}>{t("Yangi ish")}</Button>}>
        {t("Har bir ish: vazifalar, dalillar va muddatlar.")}
      </PageHead>
      <Panel>
        {loading && <Loading />}
        {data && data.length === 0 && <Empty icon={FolderKanban} title={t("Ish yo'q")}>{t("Ish advokat xulosasidan keyin ochiladi yoki o'zingiz yarating.")}</Empty>}
        <div className="list">{(data || []).map((c) => (
          <Link key={c.id} to={`/app/cases/${c.id}`} className="list-item">
            <FolderKanban size={20} color="var(--stamp)" />
            <div className="grow"><div style={{ fontWeight: 600 }}>{t(c.title)}</div><div className="small muted">{t(AREAS[c.area] || c.area)} · {c.court_name || t("sud ko'rsatilmagan")}{c.lawyer_name ? ` · ${c.lawyer_name}` : ""}</div></div>
            <span className="small muted">{c.counts.tasks_open} {t("vazifa")} · {c.counts.deadlines} {t("muddat")}</span>
          </Link>
        ))}</div>
      </Panel>
      <Modal open={open} onClose={() => setOpen(false)} title={t("Yangi ish")}>
        <form className="stack" onSubmit={(e) => { e.preventDefault(); run(async () => { await post("/cases/", f); setOpen(false); reload(); }); }}>
          <Field label={t("Nomi")}><input className="input" required value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label={t("Soha")}><select className="select" value={f.area} onChange={(e) => setF({ ...f, area: e.target.value })}>{Object.entries(AREAS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></Field>
          <Field label={t("Qisqa tavsif")}><textarea className="textarea" value={f.description} onChange={(e) => setF({ ...f, description: e.target.value })} /></Field>
          <Button variant="primary" loading={busy}>{t("Yaratish")}</Button>
        </form>
      </Modal>
    </div>
  );
}

export function CaseDetail() {
  const t = useT();
  const { id } = useParams();
  const { data: c, loading, reload } = useApi(`/cases/${id}/`);
  const tl = useApi(`/cases/${id}/timeline/`);
  const rules = useApi("/deadline-rules/");
  const [busy, run] = useAsync();
  const [task, setTask] = useState({ title: "", due_at: "" });
  const [ev, setEv] = useState({ title: "", at: "" });
  const [hear, setHear] = useState({ at: "", court: "", court_case_no: "" });
  const [calc, setCalc] = useState({ rule: "", start_date: "" });
  const [res, setRes] = useState(null);
  if (loading || !c) return <Loading rows={6} />;
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <Link to="/app/cases" className="small row" style={{ "--gap": "4px" }}><ChevronLeft size={16} />{t("Ishlarim")}</Link>
      <PageHead title={c.title} action={<a className="btn" href={c.my_sud_url} target="_blank" rel="noreferrer"><Gavel />my.sud.uz</a>}>
        {t(AREAS[c.area] || c.area)} · {c.court_name || "—"}{c.court_case_no ? ` · №${c.court_case_no}` : ""}{c.lawyer_name ? ` · ${t("Advokat")}: ${c.lawyer_name}` : ""}
      </PageHead>
      {c.description && <p>{t(c.description)}</p>}
      <div className="doc-view">
        <div className="stack">
          <Panel title={t("Vaqt chizig'i")}>
            <div className="panel-body">
              <ol className="tl">{(tl.data?.timeline || []).map((e, i) => <li key={i} className={e.kind === "event" ? "ev" : ""}><div className="xs muted">{d(e.at)}</div><div>{e.title} {e.evidence && <Badge tone="blue">{t("dalil")}</Badge>}</div></li>)}</ol>
              {tl.data?.questions?.length > 0 && <Note>{t("Aniqlashtirish kerak")}: {tl.data.questions.map((q) => t(q)).join(" ")}</Note>}
              <form className="row" style={{ marginTop: 14 }} onSubmit={(e) => { e.preventDefault(); run(async () => { await post(`/cases/${id}/events/`, ev); setEv({ title: "", at: "" }); tl.reload(); }); }}>
                <input className="input grow" placeholder={t("Voqea")} value={ev.title} onChange={(e) => setEv({ ...ev, title: e.target.value })} required />
                <input className="input" type="date" style={{ width: 170 }} value={ev.at} onChange={(e) => setEv({ ...ev, at: e.target.value })} />
                <Button>{t("Qo'shish")}</Button>
              </form>
            </div>
          </Panel>
          <Panel title={t("Vazifalar")}>
            <div className="list">{c.tasks.map((x) => (
              <label key={x.id} className="list-item check" style={{ padding: "12px 20px" }}>
                <input type="checkbox" checked={x.done} onChange={() => run(async () => { await api(`/cases/${id}/tasks/`, { method: "PATCH", body: { id: x.id, done: !x.done } }).catch(() => {}); reload(); })} />
                <span className="grow" style={{ textDecoration: x.done ? "line-through" : "none" }}>{x.title}</span>
                <span className="xs muted">{x.due_at ? d(x.due_at) : ""} · {x.assignee === "lawyer" ? t("advokat") : t("siz")}</span>
              </label>
            ))}</div>
            <form className="panel-body row" onSubmit={(e) => { e.preventDefault(); run(async () => { await post(`/cases/${id}/tasks/`, task); setTask({ title: "", due_at: "" }); reload(); }); }}>
              <input className="input grow" placeholder={t("Yangi vazifa")} value={task.title} onChange={(e) => setTask({ ...task, title: e.target.value })} required />
              <input className="input" type="date" style={{ width: 170 }} value={task.due_at} onChange={(e) => setTask({ ...task, due_at: e.target.value })} />
              <Button>{t("Qo'shish")}</Button>
            </form>
          </Panel>
        </div>
        <div className="stack">
          <Panel title={t("Muddatlar")}>
            <div className="list">{(c.deadlines || []).map((x) => (
              <div key={x.id} className="list-item"><CalendarClock size={18} color={daysLeft(x.due_at) <= 3 ? "var(--danger)" : "var(--stamp)"} />
                <div className="grow"><div className="small" style={{ fontWeight: 500 }}>{x.title}</div><div className="xs muted">{d(x.due_at)} · {daysLeft(x.due_at)} {t("kun")}{x.estimated ? ` · ${t("taxminiy")}` : ""}</div></div></div>
            ))}</div>
            <div className="panel-body stack" style={{ borderTop: "1px solid var(--rule)" }}>
              <div className="small" style={{ fontWeight: 600 }}>{t("Muddat kalkulyatori")}</div>
              <select className="select" value={calc.rule} onChange={(e) => setCalc({ ...calc, rule: e.target.value })}>
                <option value="">{t("Qoidani tanlang")}</option>{(rules.data || []).map((r) => <option key={r.code} value={r.code}>{t(r.title)}</option>)}</select>
              <input type="date" className="input" value={calc.start_date} onChange={(e) => setCalc({ ...calc, start_date: e.target.value })} />
              <Button loading={busy} disabled={!calc.rule || !calc.start_date} onClick={() => run(async () => { setRes(await post(`/cases/${id}/deadlines/calculate/`, { ...calc, save: true })); reload(); })}>{t("Hisoblash va saqlash")}</Button>
              {res && (res.found ? <Note tone="ok">{t("Taxminiy oxirgi kun")}: <b>{d(res.due_at)}</b> ({res.days_left} {t("kun")}). {t(res.norm_ref)}. {t(res.message)}</Note> : <Note tone="warn">{t(res.message)}</Note>)}
            </div>
          </Panel>
          <Panel title={t("Sud majlisi")}>
            <div className="list">{(c.hearings || []).map((h) => <div key={h.id} className="list-item"><Gavel size={18} /><div className="grow small">{dt(h.at)} · {h.court} {h.room}</div></div>)}</div>
            <form className="panel-body stack" onSubmit={(e) => { e.preventDefault(); run(async () => { await post(`/cases/${id}/hearings/`, { ...hear, at: `${hear.at}:00+05:00` }); setHear({ at: "", court: "", court_case_no: "" }); reload(); }, t("Majlis kalendarga qo'shildi: 7, 3 va 1 kun oldin eslatamiz")); }}>
              <input type="datetime-local" className="input" required value={hear.at} onChange={(e) => setHear({ ...hear, at: e.target.value })} />
              <input className="input" placeholder={t("Sud nomi")} value={hear.court} onChange={(e) => setHear({ ...hear, court: e.target.value })} />
              <input className="input" placeholder={t("Ish raqami")} value={hear.court_case_no} onChange={(e) => setHear({ ...hear, court_case_no: e.target.value })} />
              <Button>{t("Majlisni qo'shish")}</Button>
            </form>
          </Panel>
        </div>
      </div>
    </div>
  );
}

export function CalendarPage() {
  const t = useT();
  const [sp] = useSearchParams();
  const { data, reload } = useApi("/calendar/");
  const rules = useApi("/deadline-rules/");
  const [month, setMonth] = useState(() => { const n = new Date(); return new Date(n.getFullYear(), n.getMonth(), 1); });
  const [calcOpen, setCalcOpen] = useState(sp.get("calc") === "1");
  const [calc, setCalc] = useState({ rule: "", start_date: "", text: "" });
  const [res, setRes] = useState(null);
  const [busy, run] = useAsync();
  const byDay = useMemo(() => {
    const m = {}; for (const e of data || []) (m[e.date] = m[e.date] || []).push(e); return m;
  }, [data]);
  const start = new Date(month); start.setDate(1 - ((month.getDay() + 6) % 7));
  const cells = Array.from({ length: 42 }, (_, i) => { const x = new Date(start); x.setDate(start.getDate() + i); return x; });
  const todayKey = tashkentDayKey(new Date());
  const key = (x) => `${x.getFullYear()}-${String(x.getMonth() + 1).padStart(2, "0")}-${String(x.getDate()).padStart(2, "0")}`;
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Kalendar")} action={<Button variant="primary" icon={CalendarPlus} onClick={() => setCalcOpen(true)}>{t("Muddat kalkulyatori")}</Button>}>
        {t("Muddatlar va sud majlislari. Eslatma oldindan keladi.")}
      </PageHead>
      <Panel>
        <div className="panel-head">
          <Button variant="ghost" className="icon" aria-label={t("Oldingi oy")} onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() - 1, 1))}><ChevronLeft /></Button>
          <h3 className="serif" style={{ fontFamily: "var(--serif)", fontSize: 20 }}>{t(MONTHS[month.getMonth()])} {month.getFullYear()}</h3>
          <Button variant="ghost" className="icon" aria-label={t("Keyingi oy")} onClick={() => setMonth(new Date(month.getFullYear(), month.getMonth() + 1, 1))}><ChevronRight /></Button>
        </div>
        <div className="cal">
          {["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"].map((x) => <div key={x} className="dow">{t(x)}</div>)}
          {cells.map((x) => {
            const k = key(x);
            return (
              <div key={k} className={`${x.getMonth() !== month.getMonth() ? "out" : ""} ${k === todayKey ? "today" : ""}`}>
                <b>{x.getDate()}</b>
                {(byDay[k] || []).map((e) => <span key={e.id} className={`ev ${e.type === "hearing" ? "hearing" : e.estimated ? "est" : ""}`} title={e.title}>{e.time ? `${e.time.slice(0, 5)} ` : ""}{e.title}</span>)}
              </div>
            );
          })}
        </div>
      </Panel>
      <Panel title={t("Ro'yxat")}>
        <div className="list">{(data || []).filter((e) => !e.done).map((e) => (
          <div key={e.id} className="list-item">
            <div className="grow"><div style={{ fontWeight: 500 }}>{e.title}</div><div className="xs muted">{d(e.date)}{e.time ? ` ${e.time.slice(0, 5)}` : ""} · {e.days_left} {t("kun")}{e.estimated ? ` · ${t("taxminiy — advokat bilan tekshiring")}` : ""}</div></div>
            {String(e.id).startsWith("d") && <Button size="sm" variant="ghost" onClick={() => run(async () => { await patch(`/deadlines/${String(e.id).slice(1)}/`, { done: true }); reload(); })}>{t("Bajarildi")}</Button>}
          </div>
        ))}</div>
      </Panel>
      <Modal open={calcOpen} onClose={() => setCalcOpen(false)} title={t("Muddat kalkulyatori")}>
        <div className="stack">
          <p className="small muted">{t("Faqat tasdiqlangan qoidalar bo'yicha hisoblanadi.")}</p>
          <Field label={t("Qoida")}><select className="select" value={calc.rule} onChange={(e) => setCalc({ ...calc, rule: e.target.value })}>
            <option value="">{t("Vaziyat matni bo'yicha aniqlash")}</option>{(rules.data || []).map((r) => <option key={r.code} value={r.code}>{t(r.title)} — {r.period} {t(r.unit)}</option>)}</select></Field>
          {!calc.rule && <Field label={t("Vaziyat")}><input className="input" value={calc.text} onChange={(e) => setCalc({ ...calc, text: e.target.value })} placeholder={t("Masalan: ishdan bo'shatildim")} /></Field>}
          <Field label={t("Boshlanish sanasi")} hint={t((rules.data || []).find((r) => r.code === calc.rule)?.trigger)}><input type="date" className="input" value={calc.start_date} onChange={(e) => setCalc({ ...calc, start_date: e.target.value })} /></Field>
          <Button variant="primary" loading={busy} disabled={!calc.start_date} onClick={() => run(async () => { setRes(await post("/deadlines/calculate/", { ...calc, save: true })); reload(); })}>{t("Hisoblash")}</Button>
          {res && (res.found
            ? <div className="panel pad" style={{ position: "relative" }}>
                <div className="xs muted">{t(res.rule_title)}</div>
                <div className="serif" style={{ fontSize: 30, fontWeight: 700 }}>{d(res.due_at)}</div>
                <div className="small">{res.days_left} {t("kun qoldi")} · {res.period} {t(res.unit)} · {t(res.norm_ref)}</div>
                <p className="xs muted" style={{ marginTop: 6 }}>{t(res.message)} {res.approved_by ? `${t("Qoidani tasdiqlagan")}: ${res.approved_by}` : ""}</p>
              </div>
            : <Note tone="warn">{t(res.message)} <Link to="/app/lawyers?urgent=1">{t("Advokat topish")}</Link></Note>)}
        </div>
      </Modal>
    </div>
  );
}

export function Privacy() {
  const t = useT();
  const { user, signOut } = useAuth();
  const consents = useApi("/consents/");
  const log = useApi("/access-log/");
  const [tab, setTab] = useState("consents");
  const [busy, run] = useAsync();
  const [delOpen, setDelOpen] = useState(false);
  const P = { intake: "Konsultatsiya", report: "Hisobot", dispute: "Nizo", transcript: "Transkript", probono: "Pro bono" };
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Maxfiylik va ma'lumotlarim")}>{t("Hujjatlaringizni kim ko'rganini kuzating.")}</PageHead>
      <Tabs value={tab} onChange={setTab} tabs={[["consents", t("Ruxsatlar")], ["log", t("Kim ko'rdi")], ["data", t("Ma'lumotlarim")]]} />
      {tab === "consents" && <Panel>
        {(consents.data?.given || []).length === 0 && <Empty icon={ShieldCheck} title={t("Faol ruxsat yo'q")}>{t("Advokatga fayl ulashganingizda ruxsat shu yerda ko'rinadi.")}</Empty>}
        <div className="list">{(consents.data?.given || []).map((c) => (
          <div key={c.id} className="list-item">
            <div className="grow"><div style={{ fontWeight: 600 }}>{c.grantee_name}</div>
              <div className="small muted">{t(P[c.purpose] || c.purpose)} · {c.file_ids.length} {t("fayl")}{c.include_brief ? ` + brief` : ""} · {t("amal qiladi")} {d(c.expires_at)} {t("gacha")}</div></div>
            {c.is_active ? <Button size="sm" variant="danger-outline" loading={busy} onClick={() => run(async () => { await del(`/consents/${c.id}/`); consents.reload(); }, t("Ruxsat bekor qilindi"))}>{t("Bekor qilish")}</Button> : <Badge>{t("Bekor qilingan")}</Badge>}
          </div>
        ))}</div>
      </Panel>}
      {tab === "log" && <Panel>
        <div className="table-wrap"><table className="t"><thead><tr><th>{t("Vaqt")}</th><th>{t("Kim")}</th><th>{t("Nima")}</th><th>{t("Natija")}</th></tr></thead>
          <tbody>{(log.data || []).map((r) => <tr key={r.id}><td className="nowrap">{dt(r.at)}</td><td>{r.viewer} <span className="xs muted">{t(r.viewer_role)}</span></td><td>{r.object_title || `${t(r.object_type)} #${r.object_id}`}</td>
            <td>{r.allowed ? <Badge tone="ok">{t("Ruxsat bilan")}</Badge> : <Badge tone="danger">{t("Rad etildi")}</Badge>}</td></tr>)}</tbody></table></div>
        {(log.data || []).length === 0 && <Empty title={t("Hali hech kim ko'rmagan")} />}
      </Panel>}
      {tab === "data" && <div className="grid g2">
        <Panel pad className="stack"><h3>{t("Ma'lumotlarni yuklab olish")}</h3><p className="small muted">{t("Profil, suhbatlar, hujjatlar ro'yxati va ruxsatlar JSON faylda.")}</p>
          <Button icon={Download} onClick={async () => { const r = await get("/account/export/"); const blob = new Blob([JSON.stringify(r, null, 2)], { type: "application/json" }); const a = Object.assign(document.createElement("a"), { href: URL.createObjectURL(blob), download: "huquqbor-malumotlarim.json" }); a.click(); }}>{t("Yuklab olish")}</Button></Panel>
        <Panel pad className="stack"><h3>{t("Akkauntni o'chirish")}</h3><p className="small muted">{t("Ma'lumotlar 30 kun ichida o'chiriladi. Shu muddatda fikringizni o'zgartirishingiz mumkin.")}</p>
          {user?.deletion_requested_at ? <Note tone="warn">{t("O'chirish so'ralgan")}: {d(user.deletion_requested_at)}</Note>
            : <Button variant="danger-outline" icon={Trash2} onClick={() => setDelOpen(true)}>{t("Akkauntni o'chirish")}</Button>}</Panel>
      </div>}
      <Modal open={delOpen} onClose={() => setDelOpen(false)} title={t("Akkauntni o'chirishni tasdiqlang")}>
        <div className="stack"><p>{t("30 kundan keyin barcha ma'lumotlaringiz butunlay o'chiriladi. Qaytarib bo'lmaydi.")}</p>
          <div className="row" style={{ justifyContent: "flex-end" }}><Button onClick={() => setDelOpen(false)}>{t("Bekor qilish")}</Button>
            <Button variant="danger" loading={busy} onClick={() => run(async () => { await post("/account/delete/", { confirm: true }); setDelOpen(false); signOut(); }, t("O'chirish rejalashtirildi"))}>{t("O'chirish")}</Button></div></div>
      </Modal>
    </div>
  );
}

export function Plans() {
  const t = useT();
  const { user } = useAuth();
  const { data } = useApi("/plans/");
  const [busy, run] = useAsync();
  const aud = user?.role === "lawyer" ? "lawyer" : user?.role === "business" ? "business" : "client";
  const rows = (data || []).filter((p) => p.audience === aud).sort((a, b) => a.price - b.price);
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Tariflar")}>{t("Asosiy yordam bepul. Narxlar demo.")}</PageHead>
      <div className="grid g3">
        {rows.map((p) => (
          <Panel key={p.code} pad className="stack" style={{ "--gap": "12px", borderColor: user?.plan === p.code ? "var(--stamp)" : undefined }}>
            <div className="row between"><h3>{t(p.title)}</h3>{user?.plan === p.code && <Badge tone="blue">{t("Joriy")}</Badge>}</div>
            <div><span className="serif" style={{ fontSize: 34, fontWeight: 700 }}>{p.price ? money(p.price) : t("Bepul")}</span>{p.price ? <span className="muted"> / {t("oy")}</span> : null}</div>
            <ul className="small" style={{ paddingLeft: 18, margin: 0 }}>{p.features.map((f) => <li key={f}>{t(f)}</li>)}</ul>
            {p.price > 0 && user?.plan !== p.code && <Button variant="primary" loading={busy} onClick={() => run(async () => { const r = await post("/subscriptions/", { plan: p.code }); if (r.payment) window.location.href = r.payment.checkout_url; })}>{t("Ulanish")}</Button>}
          </Panel>
        ))}
      </div>
    </div>
  );
}

export function SettingsPage() {
  const t = useT();
  const { user, setUser, prefs, savePrefs } = useAuth();
  const [f, setF] = useState(() => ({ full_name: user?.full_name || "", quiet_hours_start: user?.quiet_hours_start ?? "", quiet_hours_end: user?.quiet_hours_end ?? "",
    channels: user?.notification_prefs?.channels || ["inapp"], allow_anonymized_eval: !!user?.allow_anonymized_eval }));
  const [busy, run] = useAsync();
  const [mfa, setMfa] = useState(null);
  const [code, setCode] = useState("");
  const save = () => run(async () => setUser(await put("/profile/", { full_name: f.full_name, quiet_hours_start: f.quiet_hours_start === "" ? null : Number(f.quiet_hours_start),
    quiet_hours_end: f.quiet_hours_end === "" ? null : Number(f.quiet_hours_end), notification_prefs: { ...(user.notification_prefs || {}), channels: f.channels },
    allow_anonymized_eval: f.allow_anonymized_eval })), t("Saqlandi"));
  const ch = (k) => setF({ ...f, channels: f.channels.includes(k) ? f.channels.filter((x) => x !== k) : [...f.channels, k] });
  return (
    <div className="stack" style={{ "--gap": "20px", maxWidth: 820 }}>
      <PageHead title={t("Sozlamalar")} />
      <Panel title={t("Til va ko'rinish")}><div className="panel-body stack">
        <div className="row between"><span>{t("Til va yozuv")}</span>
          <LanguagePicker /></div>
        <label className="check"><input type="checkbox" checked={prefs.largeFont} onChange={(e) => savePrefs({ largeFont: e.target.checked })} />{t("Katta shrift (ko'rish qulayligi)")}</label>
      </div></Panel>
      <Panel title={t("Profil va bildirishnomalar")}><div className="panel-body stack">
        <Field label={t("F.I.Sh.")}><input className="input" value={f.full_name} onChange={(e) => setF({ ...f, full_name: e.target.value })} /></Field>
        <div className="row">{[["inapp", "Ilovada"], ["telegram", "Telegram"], ["sms", "SMS"]].map(([k, l]) => <label key={k} className="check"><input type="checkbox" checked={f.channels.includes(k)} onChange={() => ch(k)} />{t(l)}</label>)}</div>
        <div className="row"><Field label={t("Sokin soatlar boshlanishi")}><input className="input" type="number" min="0" max="23" value={f.quiet_hours_start} onChange={(e) => setF({ ...f, quiet_hours_start: e.target.value })} /></Field>
          <Field label={t("tugashi")}><input className="input" type="number" min="0" max="23" value={f.quiet_hours_end} onChange={(e) => setF({ ...f, quiet_hours_end: e.target.value })} /></Field></div>
        <p className="xs muted">{t("Sokin soatlarda faqat muhim xabarlar keladi.")}</p>
        <label className="check"><input type="checkbox" checked={f.allow_anonymized_eval} onChange={(e) => setF({ ...f, allow_anonymized_eval: e.target.checked })} />{t("Anonimlashtirilgan savollarim AI sifatini oshirishda ishlatilishiga roziman")}</label>
        <div><Button variant="primary" loading={busy} onClick={save}>{t("Saqlash")}</Button></div>
      </div></Panel>
      <Panel title={t("Xavfsizlik")}><div className="panel-body stack">
        <div className="row between"><span>{t("Telegram")}: {user?.telegram_id ? <Badge tone="ok">{t("ulangan")}</Badge> : <span className="muted">{t("ulanmagan — botda «Akkauntni ulash» tugmasini bosing")}</span>}</span></div>
        <div className="row between"><span>{t("Ikki bosqichli tekshiruv (2FA)")}: {user?.totp_enabled ? <Badge tone="ok" icon={BadgeCheck}>{t("yoqilgan")}</Badge> : <span className="muted">{t("o'chiq")}</span>}</span>
          {!user?.totp_enabled && <Button size="sm" onClick={() => run(async () => { const r = await post("/auth/2fa/setup/"); setMfa(r); setCode(r.dev_totp || ""); })}>{t("Yoqish")}</Button>}</div>
        {mfa && <div className="stack"><Note>{t("Authenticator ilovasiga kalitni qo'shing")}: <code>{mfa.secret}</code></Note>
          <div className="row"><input className="input otp" style={{ width: 200 }} value={code} onChange={(e) => setCode(e.target.value)} maxLength={6} />
            <Button variant="primary" onClick={() => run(async () => { const r = await post("/auth/2fa/enable/", { code }); setUser(r.user); setMfa(null); }, t("2FA yoqildi"))}>{t("Tasdiqlash")}</Button></div></div>}
      </div></Panel>
      <Link to="/app/privacy" className="panel pad row between" style={{ textDecoration: "none", color: "inherit" }}>
        <span className="row" style={{ "--gap": "10px" }}><ShieldCheck size={20} color="var(--stamp)" /><b>{t("Maxfiylik va ruxsatlar")}</b></span>
        <ChevronRight size={18} />
      </Link>
      <p className="xs muted"><MessagesSquare size={14} style={{ display: "inline", verticalAlign: -2 }} /> {t("Telefon")}: {user?.phone}</p>
    </div>
  );
}
