import LawyerAvatar, { PortraitCanvas } from "../../components/LawyerAvatar";
import { useEffect, useMemo, useRef, useState } from "react";
import { Link } from "react-router-dom";
import { AlertTriangle, CalendarRange, Check, FileText, Lock, Plus, ShieldCheck, Sparkles, Unlock, Video, X } from "lucide-react";
import { Stamp } from "../../components/brand";
import { Avatar, Badge, Button, Empty, Field, Loading, Metric, Modal, Note, PageHead, Panel, Seg, Tabs, useAsync } from "../../components/ui";
import { del, get, patch, post, put } from "../../lib/api";
import { useApi } from "../../lib/hooks";
import { useT } from "../../lib/i18n";
import { AREAS, LANGS, MODES, d, dt, hm, money, st, tashkentDayKey } from "../../lib/format";

export function LawyerHome() {
  const t = useT();
  const { data, loading } = useApi("/lawyer/dashboard/");
  if (loading || !data) return <Loading rows={6} />;
  const p = data.profile;
  return (
    <div className="stack" style={{ "--gap": "22px" }}>
      <PageHead title={t("Bugungi ish")}>{t("Bugungi ishlar.")}</PageHead>
      {p.status !== "verified" && <Note tone="warn">{t("Profilingiz holati")}: <b>{t(p.status_label)}</b>. {t("Tasdiqlanmaguncha katalogda ko'rinmaysiz.")} <Link to="/lawyer/profile">{t("Profilga o'tish")}</Link></Note>}
      <div className="grid g4">
        <Metric value={data.pending_requests} label={t("javob kutayotgan so'rov")} tone={data.pending_requests ? "danger" : undefined} />
        <Metric value={data.summaries_to_approve} label={t("tasdiqlanmagan xulosa")} />
        <Metric value={data.completed_30d} label={t("30 kunda konsultatsiya")} />
        <Metric value={money(data.revenue_30d)} label={t("30 kunlik tushum")} />
      </div>
      <div className="doc-view">
        <Panel title={t("Yaqin konsultatsiyalar")} action={<Link to="/lawyer/requests" className="small">{t("Hammasi")}</Link>}>
          {data.upcoming.length === 0 && <Empty title={t("Yaqin konsultatsiya yo'q")}>{t("Jadvalingizda bo'sh vaqt borligini tekshiring")}: {data.free_slots_7d} {t("ta slot")} (7 {t("kun")}).</Empty>}
          <div className="list">{data.upcoming.map((b) => (
            <div key={b.id} className="list-item">
              <div style={{ minWidth: 60 }}><b>{hm(b.slot.start)}</b><div className="xs muted">{d(b.slot.start)}</div></div>
              <div className="grow"><b>{b.client?.name}</b><div className="small muted">{b.package.title} · {t(AREAS[b.area] || b.area)}</div></div>
              {b.meeting_url && <a className="btn sm" href={b.meeting_url} target="_blank" rel="noreferrer"><Video />{t("Kirish")}</a>}
            </div>
          ))}</div>
        </Panel>
        <Panel pad className="stack">
          <div className="row" style={{ "--gap": "14px" }}>
            {p.status === "verified" ? <Stamp size={92} top="LITSENZIYA TEKSHIRILDI" bottom="HUQUQBOR" center="✓" sub={d(p.verified_at)} />
              : <Stamp size={92} top="TEKSHIRUVDA" bottom="HUQUQBOR" center="…" color="#A86A00" />}
            <div className="stack" style={{ "--gap": "4px" }}>
              <b>{t(p.status_label)}</b>
              <span className="small muted">{t("Keyingi reestr tekshiruvi")}: {d(p.next_check_at)}</span>
              <span className="small">★ {p.rating} · {p.reviews_count} {t("sharh")} · {p.response_minutes} {t("daq. javob")}</span>
            </div>
          </div>
        </Panel>
      </div>
    </div>
  );
}

function BookingRow({ b, onChange }) {
  const t = useT();
  const [busy, run] = useAsync();
  const [open, setOpen] = useState(false);
  const [declare, setDeclare] = useState(false);
  const [meetOpen, setMeetOpen] = useState(false);
  const [meetUrl, setMeetUrl] = useState("");
  const [brief, setBrief] = useState(null);
  const [summary, setSummary] = useState(null);
  const [notes, setNotes] = useState("");
  const act = (path, body, ok) => run(async () => { await post(path, body); onChange(); }, ok);
  const openBrief = () => run(async () => { setBrief(await get(`/bookings/${b.id}/intake-brief/`).catch(() => ({ shared: false }))); setOpen(true); });
  return (
    <div className="list-item" style={{ alignItems: "flex-start" }}>
      <Avatar name={b.client?.name || "?"} size={40} color="#3B4366" />
      <div className="grow stack" style={{ "--gap": "4px" }}>
        <div className="row" style={{ "--gap": "8px" }}><b>{b.client?.name}</b><Badge tone="blue">{t(b.status_label)}</Badge>
          {b.conflict_check_required && <Badge tone="warn" icon={AlertTriangle}>{t("Konflikt ehtimoli")}</Badge>}</div>
        <span className="small muted">{dt(b.slot.start)} · {b.package.title} · {t(MODES[b.mode] || b.mode)} · {money(b.price)}</span>
        {b.status === "confirmed" && b.lawyer_deadline_at && <span className="xs" style={{ color: "var(--danger)" }}>{t("Javob berish muddati")}: {hm(b.lawyer_deadline_at)} — {t("aks holda bron avtomatik bekor bo'ladi")}</span>}
        {b.counterparty && <span className="xs muted">{t("Qarshi taraf")}: {b.counterparty}</span>}
        <div className="row" style={{ "--gap": "6px", marginTop: 6 }}>
          {b.status === "confirmed" && <>
            <Button size="sm" variant="primary" icon={Check} loading={busy} onClick={() => (b.conflict_check_required ? setDeclare(true) : act(`/lawyer/requests/${b.id}/accept/`, {}, t("Qabul qilindi")))}>{t("Qabul qilish")}</Button>
            <Button size="sm" icon={X} onClick={() => act(`/lawyer/requests/${b.id}/decline/`, { reason: "Advokat rad etdi" }, t("Rad etildi, mijozga to'liq qaytariladi"))}>{t("Rad etish")}</Button>
          </>}
          {["accepted", "reminded"].includes(b.status) && <>
            {b.meeting_url && <a className="btn sm" href={b.meeting_url} target="_blank" rel="noreferrer"><Video />{b.meeting_url.startsWith("https://meet.google.com/") ? "Google Meet" : t("Uchrashuv")}</a>}
            {b.mode === "video" && <Button size="sm" onClick={() => {
              setMeetUrl(b.meeting_url?.startsWith("https://meet.google.com/") ? b.meeting_url : "");
              setMeetOpen(true);
            }}>{t("Google Meet havolasi")}</Button>}
            <Button size="sm" icon={FileText} onClick={openBrief}>{t("Brief")}</Button>
            <Button size="sm" variant="primary" onClick={() => act(`/bookings/${b.id}/complete/`, {}, t("Bo'lib o'tdi deb belgilandi"))}>{t("Bo'lib o'tdi")}</Button>
            <Button size="sm" variant="ghost" onClick={() => act(`/bookings/${b.id}/no-show/`, {}, t("Belgilandi"))}>{t("Mijoz kelmadi")}</Button>
          </>}
          {["completed", "finalized"].includes(b.status) && !b.summary_approved && <Button size="sm" variant="primary" icon={Sparkles} onClick={async () => { const s = await get(`/consultations/${b.id}/summary/`).catch(() => null); setSummary(s || { draft: "", action_plan: [] }); }}>{t("Xulosa")}</Button>}
          {b.summary_approved && <Badge tone="ok">{t("Xulosa tasdiqlangan")}</Badge>}
        </div>
      </div>
      <Modal open={meetOpen} onClose={() => setMeetOpen(false)} title="Google Meet">
        <form className="stack" onSubmit={(e) => {
          e.preventDefault();
          run(async () => {
            await post(`/bookings/${b.id}/meet/`, { url: meetUrl.trim() });
            setMeetOpen(false); onChange();
          }, t("Havola saqlandi"));
        }}>
          <a href="https://meet.google.com/" target="_blank" rel="noreferrer">{t("Google Meet orqali uchrashuv yaratish")}</a>
          <Field label={t("Google Meet havolasi")} hint={t("Kelgusi uchrashuv uchun havolani yarating va shu yerga joylang.")}>
            <input required type="url" className="input" value={meetUrl} placeholder="https://meet.google.com/abc-defg-hij" onChange={(e) => setMeetUrl(e.target.value)} />
          </Field>
          <button className="btn primary" disabled={busy} type="submit">{t("Saqlash")}</button>
        </form>
      </Modal>
      <Modal open={declare} onClose={() => setDeclare(false)} title={t("Manfaatlar to'qnashuvi deklaratsiyasi")}>
        <div className="stack">
          <Note tone="warn">{t("Qarshi taraf mijozlaringizdan biriga o'xshaydi. Manfaatlar to'qnashuvi yo'qligini tasdiqlang.")}</Note>
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <Button onClick={() => { setDeclare(false); act(`/lawyer/requests/${b.id}/decline/`, { reason: "Manfaatlar to'qnashuvi" }); }}>{t("To'qnashuv bor — rad etish")}</Button>
            <Button variant="primary" onClick={() => { setDeclare(false); act(`/lawyer/requests/${b.id}/accept/`, { no_conflict: true }, t("Qabul qilindi")); }}>{t("To'qnashuv yo'q — qabul qilish")}</Button>
          </div>
        </div>
      </Modal>
      <Modal open={open} onClose={() => setOpen(false)} title={t("Intake brief")} wide>
        {brief?.shared ? <div className="stack">
          {Object.entries(brief.brief || {}).map(([k, v]) => (
            <div key={k}><div className="small" style={{ fontWeight: 600, textTransform: "capitalize" }}>{t(k)}</div>
              {Array.isArray(v) ? <ul className="small" style={{ paddingLeft: 18, margin: 0 }}>{v.map((x, i) => <li key={i}>{typeof x === "string" ? x : x.title || x.label || JSON.stringify(x)}</li>)}</ul> : <p className="small">{String(v)}</p>}</div>
          ))}
          <div className="small" style={{ fontWeight: 600 }}>{t("Ulashilgan fayllar")}</div>
          {brief.files.map((f) => <Link key={f.id} to={`/app/documents/${f.id}`} className="small">{f.title} · {f.pages} {t("bet")}</Link>)}
          <p className="xs muted">{t("Faqat mijoz ruxsat bergan fayllar ko'rinadi.")}</p>
        </div> : <Empty icon={Lock} title={t("Mijoz hali brief ulashmagan")} />}
      </Modal>
      <Modal open={!!summary} onClose={() => setSummary(null)} title={t("Konsultatsiya xulosasi")} wide>
        {summary && <div className="stack">
          <Note>{t("AI qoralamasi siz tasdiqlamaguncha mijozga ko'rinmaydi.")}</Note>
          <Field label={t("Konsultatsiya qaydlari")}><textarea className="textarea" value={notes} onChange={(e) => setNotes(e.target.value)} placeholder={t("Asosiy maslahatlar, keyingi qadamlar, muddatlar…")} /></Field>
          <Button icon={Sparkles} loading={busy} onClick={() => run(async () => { const r = await post(`/consultations/${b.id}/summary/draft/`, { notes }); setSummary({ ...summary, draft: r.draft, action_plan: r.action_plan }); })}>{t("AI qoralama")}</Button>
          <Field label={t("Xulosa matni (tahrirlang)")}><textarea className="textarea" style={{ minHeight: 200 }} value={summary.final || summary.draft || ""} onChange={(e) => setSummary({ ...summary, final: e.target.value })} /></Field>
          {summary.action_plan?.length > 0 && <ol className="small" style={{ paddingLeft: 18 }}>{summary.action_plan.map((a, i) => <li key={i}>{a.title || a}</li>)}</ol>}
          <Button variant="primary" loading={busy} disabled={!(summary.final || summary.draft)} onClick={() => run(async () => { await post(`/consultations/${b.id}/summary/approve/`, { text: summary.final || summary.draft, action_plan: summary.action_plan }); setSummary(null); onChange(); }, t("Xulosa tasdiqlandi va mijozga yuborildi"))}>{t("Tasdiqlash va yuborish")}</Button>
        </div>}
      </Modal>
    </div>
  );
}

export function Requests() {
  const t = useT();
  const { data, loading, reload } = useApi("/lawyer/requests/");
  const [tab, setTab] = useState("new");
  const groups = { new: ["confirmed"], upcoming: ["accepted", "reminded"], done: ["completed", "finalized", "no_show"], cancelled: ["cancelled", "dispute"] };
  const rows = (data || []).filter((b) => groups[tab].includes(b.status));
  return (
    <div className="stack">
      <PageHead title={t("So'rovlar va konsultatsiyalar")}>{t("2 soat ichida javob bering, aks holda bron bekor bo'ladi.")}</PageHead>
      <Tabs value={tab} onChange={setTab} tabs={[["new", t("Yangi"), (data || []).filter((b) => b.status === "confirmed").length], ["upcoming", t("Kelgusi")], ["done", t("O'tgan")], ["cancelled", t("Bekor / nizo")]]} />
      <Panel>{loading && <Loading />}{data && rows.length === 0 && <Empty title={t("Bu bo'limda yozuv yo'q")} />}
        <div className="list">{rows.map((b) => <BookingRow key={b.id} b={b} onChange={reload} />)}</div></Panel>
    </div>
  );
}

const DOW = ["Du", "Se", "Ch", "Pa", "Ju", "Sh", "Ya"];
export function Schedule() {
  const t = useT();
  const { data, reload } = useApi("/lawyer/schedule/");
  const [busy, run] = useAsync();
  const [tpl, setTpl] = useState({ days: { 0: [["09:00", "13:00"], ["14:00", "18:00"]], 1: [["09:00", "13:00"], ["14:00", "18:00"]], 2: [["09:00", "13:00"]], 3: [["09:00", "13:00"], ["14:00", "18:00"]], 4: [["09:00", "13:00"]] }, slot_minutes: 60, mode: "video", weeks: 2 });
  const byDay = useMemo(() => { const m = new Map(); for (const s of data || []) { const k = tashkentDayKey(s.start); if (!m.has(k)) m.set(k, []); m.get(k).push(s); } return m; }, [data]);
  const toggleDay = (i) => setTpl({ ...tpl, days: { ...tpl.days, [i]: tpl.days[i]?.length ? [] : [["09:00", "13:00"], ["14:00", "18:00"]] } });
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Jadval")}>{t("Ish vaqtini belgilang — bo'sh vaqtlar o'zi yaratiladi.")}</PageHead>
      <Panel title={t("Haftalik shablon")}><div className="panel-body stack">
        <div className="row" style={{ "--gap": "6px" }}>{DOW.map((x, i) => <button key={x} className={`day ${tpl.days[i]?.length ? "on" : ""}`} onClick={() => toggleDay(i)}><b style={{ fontSize: 15 }}>{t(x)}</b><span>{tpl.days[i]?.map((r) => r.join("–")).join(", ") || t("dam")}</span></button>)}</div>
        <div className="row">
          <Field label={t("Slot davomiyligi")}><Seg value={String(tpl.slot_minutes)} onChange={(v) => setTpl({ ...tpl, slot_minutes: Number(v) })} options={[["30", t("30 daq")], ["60", t("60 daq")]]} /></Field>
          <Field label={t("Format")}><Seg value={tpl.mode} onChange={(v) => setTpl({ ...tpl, mode: v })} options={Object.entries(MODES).map(([k, l]) => [k, t(l)])} /></Field>
          <Field label={t("Necha hafta oldinga")}><Seg value={String(tpl.weeks)} onChange={(v) => setTpl({ ...tpl, weeks: Number(v) })} options={[["1", "1"], ["2", "2"], ["4", "4"]]} /></Field>
        </div>
        <div><Button variant="primary" icon={CalendarRange} loading={busy} onClick={() => run(async () => { const r = await put("/lawyer/schedule/", tpl); reload(); return r; }, t("Slotlar yaratildi"))}>{t("Slotlarni yaratish")}</Button></div>
      </div></Panel>
      <Panel title={t("Kelgusi 3 hafta")}>
        <div className="panel-body stack">{[...byDay.entries()].map(([k, list]) => (
          <div key={k} className="row top" style={{ "--gap": "14px" }}>
            <div style={{ width: 90 }}><b>{d(`${k}T12:00:00`)}</b></div>
            <div className="slots grow">{list.map((s) => (
              <button key={s.id} className="slot" title={s.status} disabled={["held", "booked"].includes(s.status)}
                style={{ background: s.status === "booked" ? "var(--ink)" : s.status === "blocked" ? "var(--paper)" : s.status === "held" ? "var(--warn-tint)" : undefined, color: s.status === "booked" ? "#fff" : s.status === "blocked" ? "var(--ink-3)" : undefined, textDecoration: s.status === "blocked" ? "line-through" : undefined }}
                onClick={() => run(async () => { await post(`/lawyer/slots/${s.id}/${s.status === "blocked" ? "unblock" : "block"}/`); reload(); })}>
                {hm(s.start)} {s.status === "blocked" ? <Unlock size={12} style={{ display: "inline" }} /> : s.status === "free" ? <Lock size={12} style={{ display: "inline", opacity: .4 }} /> : null}
              </button>
            ))}</div>
          </div>
        ))}
        {(data || []).length === 0 && <Empty title={t("Slot yo'q")}>{t("Yuqoridagi shablon bilan yarating.")}</Empty>}
        <p className="xs muted">{t("Qora — band, sariq — mijoz tasdiqlayapti, chizilgan — yopiq. Bo'sh slotni bosib yoping.")}</p></div>
      </Panel>
    </div>
  );
}

export function Packages() {
  const t = useT();
  const { data, reload } = useApi("/lawyer/packages/");
  const [busy, run] = useAsync();
  const empty = { title: "", scope: "", duration_min: 30, price: 150000, modes: ["video"], is_urgent: false, requires_agreement: false, includes: [] };
  const [f, setF] = useState(null);
  const save = () => run(async () => { if (f.id) await patch(`/lawyer/packages/${f.id}/`, f); else await post("/lawyer/packages/", f); setF(null); reload(); }, t("Saqlandi"));
  return (
    <div className="stack">
      <PageHead title={t("Xizmat paketlari")} action={<Button variant="primary" icon={Plus} onClick={() => setF(empty)}>{t("Yangi paket")}</Button>}>
        {t("Mijoz bron qilishdan oldin narx, mazmun va davomiylikni aniq ko'radi.")}
      </PageHead>
      <div className="grid g3">{(data || []).map((p) => (
        <Panel key={p.id} pad className="stack" style={{ "--gap": "8px", opacity: p.active ? 1 : .55 }}>
          <div className="row between"><b>{p.title}</b>{!p.active && <Badge>{t("o'chiq")}</Badge>}</div>
          <div className="serif" style={{ fontSize: 24, fontWeight: 700 }}>{money(p.price)}</div>
          <p className="small muted">{p.scope}</p>
          <span className="xs muted">{p.duration_min} {t("daq")} · {p.modes.map((m) => t(MODES[m] || m)).join(", ")}{p.requires_agreement ? ` · ${t("shartnoma bilan")}` : ""}</span>
          <div className="row"><Button size="sm" onClick={() => setF(p)}>{t("Tahrirlash")}</Button>
            <Button size="sm" variant="ghost" onClick={() => run(async () => { await patch(`/lawyer/packages/${p.id}/`, { active: !p.active }); reload(); })}>{p.active ? t("O'chirish") : t("Yoqish")}</Button></div>
        </Panel>
      ))}</div>
      <Modal open={!!f} onClose={() => setF(null)} title={f?.id ? t("Paketni tahrirlash") : t("Yangi paket")}>
        {f && <div className="stack">
          <Field label={t("Nomi")}><input className="input" value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label={t("Nima kiradi")}><textarea className="textarea" value={f.scope} onChange={(e) => setF({ ...f, scope: e.target.value })} /></Field>
          <div className="row"><Field label={t("Narx (so'm)")}><input className="input" inputMode="numeric" value={f.price} onChange={(e) => setF({ ...f, price: Number(e.target.value.replace(/\D/g, "")) })} /></Field>
            <Field label={t("Davomiylik (daq)")}><input className="input" inputMode="numeric" value={f.duration_min} onChange={(e) => setF({ ...f, duration_min: Number(e.target.value.replace(/\D/g, "")) })} /></Field></div>
          <div className="row">{Object.entries(MODES).map(([k, l]) => <label key={k} className="check"><input type="checkbox" checked={f.modes.includes(k)} onChange={() => setF({ ...f, modes: f.modes.includes(k) ? f.modes.filter((x) => x !== k) : [...f.modes, k] })} />{t(l)}</label>)}</div>
          <label className="check"><input type="checkbox" checked={f.requires_agreement} onChange={(e) => setF({ ...f, requires_agreement: e.target.checked })} />{t("Vakillik — yozma shartnoma talab qilinadi")}</label>
          <label className="check"><input type="checkbox" checked={f.is_urgent} onChange={(e) => setF({ ...f, is_urgent: e.target.checked })} />{t("Shoshilinch paket")}</label>
          <Button variant="primary" loading={busy} onClick={save}>{t("Saqlash")}</Button>
        </div>}
      </Modal>
    </div>
  );
}

export function Clients() {
  const t = useT();
  const { data, reload } = useApi("/lawyer/clients/");
  const [busy, run] = useAsync();
  const [task, setTask] = useState({});
  return (
    <div className="stack">
      <PageHead title={t("Mijozlar (mini-CRM)")}>{t("Qabul qilgan mijozlaringiz.")}</PageHead>
      <Panel><div className="list">
        {(data || []).length === 0 && <Empty title={t("Mijoz yo'q")} />}
        {(data || []).map((m) => (
          <div key={m.id} className="stack" style={{ padding: "16px 20px", "--gap": "8px" }}>
            <div className="row between"><div><b>{m.title}</b><div className="xs muted">{t(m.client_label)} · {d(m.created_at)}</div></div><Badge tone={m.status === "active" ? "ok" : ""}>{m.status === "active" ? t("faol") : t("yopilgan")}</Badge></div>
            {m.tasks.map((x) => <label key={x.id} className="check small"><input type="checkbox" checked={x.done} onChange={() => run(async () => { await patch(`/lawyer/tasks/${x.id}/`, { done: !x.done }); reload(); })} />{x.title} {x.due_at && <span className="muted">· {d(x.due_at)}</span>}</label>)}
            <form className="row" onSubmit={(e) => { e.preventDefault(); run(async () => { await post("/lawyer/tasks/", { title: task[m.id], matter: m.id }); setTask({ ...task, [m.id]: "" }); reload(); }); }}>
              <input className="input grow" style={{ minHeight: 34 }} placeholder={t("Vazifa qo'shish")} value={task[m.id] || ""} onChange={(e) => setTask({ ...task, [m.id]: e.target.value })} />
              <Button size="sm" disabled={!task[m.id]}>{t("Qo'shish")}</Button>
            </form>
          </div>
        ))}
      </div></Panel>
    </div>
  );
}

export function Copilot() {
  const t = useT();
  const [task, setTask] = useState("search");
  const [text, setText] = useState("");
  const [res, setRes] = useState(null);
  const [busy, run] = useAsync();
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Advokat yordamchisi")}>{t("Manba qidirish, qoralama va iqtibos tekshiruvi.")}</PageHead>
      <Panel pad className="stack">
        <Seg value={task} onChange={(v) => { setTask(v); setRes(null); }} options={[["search", t("Manba qidirish")], ["draft", t("Qoralama")], ["check", t("Sitata tekshiruvi")]]} />
        <textarea className="textarea" style={{ minHeight: 140 }} value={text} onChange={(e) => setText(e.target.value)}
          placeholder={task === "check" ? t("Matnni qo'ying: «iqtiboslar» va 12-modda kabi havolalar tekshiriladi") : t("Masala yoki so'rov…")} />
        <div><Button variant="primary" icon={Sparkles} loading={busy} disabled={text.trim().length < 3} onClick={() => run(async () => setRes(await post("/lawyer/copilot/", { task, text })))}>{t("Bajarish")}</Button></div>
      </Panel>
      {res?.results && <Panel><div className="list">{res.results.map((h) => (
        <div key={h.article_id} style={{ padding: "14px 20px" }}><a href={h.url} target="_blank" rel="noreferrer" className="small" style={{ fontWeight: 600 }}>{t(h.label)} — {t(h.title)}</a>
          {h.is_demo && <Badge tone="warn">{t("demo")}</Badge>}<p className="quote" style={{ marginTop: 4 }}>{h.text}</p></div>))}</div></Panel>}
      {res?.draft && <Panel pad><pre className="paper-text" style={{ padding: 0 }}>{res.draft}</pre></Panel>}
      {res?.checks && <Panel><div className="list">{res.checks.map((c, i) => (
        <div key={i} className="list-item">{c.found ? <Badge tone="ok">{t("topildi")}</Badge> : <Badge tone="danger">{t("topilmadi")}</Badge>}
          <span className="small grow">{c.quote ? `«${c.quote}»` : `${c.article_no}-${t("modda")}`}</span><span className="xs muted">{t(c.label)}</span></div>))}</div>
        <p className="xs muted" style={{ padding: "8px 20px" }}>{t(res.note)}</p></Panel>}
    </div>
  );
}

export function LawyerReviews() {
  const t = useT();
  const { data, reload } = useApi("/lawyer/reviews/");
  const [reply, setReply] = useState({});
  const [busy, run] = useAsync();
  return (
    <div className="stack">
      <PageHead title={t("Sharhlar")}>{t("Har bir sharhga bitta javob yozasiz.")}</PageHead>
      <Panel><div className="list">{(data || []).map((r) => (
        <div key={r.id} className="stack" style={{ padding: "16px 20px", "--gap": "6px" }}>
          <div className="row between"><b>{"★".repeat(r.score)}<span className="muted">{"★".repeat(5 - r.score)}</span></b><span className="xs muted">{d(r.created_at)} · {t(r.status)}</span></div>
          <p>{r.text}</p>
          {r.reply ? <p className="small" style={{ paddingLeft: 12, borderLeft: "2px solid var(--stamp)" }}>{r.reply} <span className="xs muted">({t(st(r.reply_status))})</span></p>
            : r.status === "published" && <div className="row"><input className="input grow" value={reply[r.id] || ""} onChange={(e) => setReply({ ...reply, [r.id]: e.target.value })} placeholder={t("Javobingiz")} />
              <Button loading={busy} disabled={!reply[r.id]} onClick={() => run(async () => { await post(`/lawyer/reviews/${r.id}/reply/`, { text: reply[r.id] }); reload(); }, t("Javob moderatsiyaga yuborildi"))}>{t("Javob berish")}</Button></div>}
        </div>
      ))}{(data || []).length === 0 && <Empty title={t("Sharh yo'q")} />}</div></Panel>
    </div>
  );
}

export function LawyerPayments() {
  const t = useT();
  const { data } = useApi("/lawyer/payments/");
  return (
    <div className="stack">
      <PageHead title={t("To'lovlar")}>{t("To'lovlar to'g'ridan-to'g'ri hisobingizga tushadi.")}</PageHead>
      <div className="grid g3">{(data?.totals || []).map((x) => <Metric key={x.status} value={money(x.s)} label={`${t(st(x.status))} · ${x.n}`} />)}</div>
      <Panel><div className="table-wrap"><table className="t"><thead><tr><th>#</th><th>{t("Paket")}</th><th>{t("Summa")}</th><th>{t("Holat")}</th><th>{t("Merchant")}</th><th>{t("Sana")}</th></tr></thead>
        <tbody>{(data?.items || []).map((p) => <tr key={p.id}><td>{p.booking}</td><td>{p.package}</td><td className="num">{money(p.amount)}</td><td><Badge tone={p.status === "paid" ? "ok" : ""}>{t(st(p.status))}</Badge></td><td className="xs">{p.merchant_id}</td><td className="nowrap">{d(p.paid_at || p.created_at)}</td></tr>)}</tbody></table></div></Panel>
    </div>
  );
}

function PortraitCrop({ photo, busy, cancel, save }) {
  const t = useT();
  const [src, setSrc] = useState("");
  const [dimensions, setDimensions] = useState(null);
  const [invalid, setInvalid] = useState(photo.size > 5 * 1024 * 1024);
  const [crop, setCrop] = useState({ x: .5, y: .5, zoom: 1 });
  const drag = useRef(null);
  useEffect(() => {
    if (invalid) return;
    const url = URL.createObjectURL(photo);
    setSrc(url);
    return () => URL.revokeObjectURL(url);
  }, [photo, invalid]);
  const [w, h] = dimensions || [1, 1];
  const side = Math.min(w, h) / crop.zoom;
  const clamp = n => Math.max(0, Math.min(1, n));
  function move(e) {
    const start = drag.current;
    if (!start || start.id !== e.pointerId) return;
    const scale = side / e.currentTarget.getBoundingClientRect().width;
    setCrop({ zoom: crop.zoom,
      x: w > side ? clamp(start.x - (e.clientX - start.left) * scale / (w - side)) : .5,
      y: h > side ? clamp(start.y - (e.clientY - start.top) * scale / (h - side)) : .5 });
  }
  return <Modal open title={t("Rasmni markazga joylashtiring")} onClose={busy ? undefined : cancel}>
    <div className="stack" style={{ "--gap": "16px" }}>
      {invalid ? <Note tone="warn">{t(photo.size > 5 * 1024 * 1024 ? "Rasm hajmi 5 MB dan oshmasligi kerak." : "Rasmni yuklab bo‘lmadi. JPG, PNG yoki WebP faylini tanlang.")}</Note> : <>
        {src && <PortraitCanvas className="portrait-preview" src={src} crop={crop}
          onReady={(width, height) => {
            if (Math.min(width, height) < 100 || width * height > 24000000) setInvalid(true);
            else setDimensions([width, height]);
          }} onError={() => setInvalid(true)}
          onPointerDown={e => {
            e.currentTarget.setPointerCapture(e.pointerId);
            drag.current = { id: e.pointerId, x: crop.x, y: crop.y, left: e.clientX, top: e.clientY };
          }} onPointerMove={move} onLostPointerCapture={() => { drag.current = null; }} />}
        <div className="small muted">{t("Avval rasmni kattalashtiring, so‘ng yuzni doira markaziga suring.")}</div>
        {dimensions && [["zoom", "Masshtab", 1, Math.min(3, Math.min(w, h) / 100)],
          ["x", "Gorizontal", 0, 1], ["y", "Vertikal", 0, 1]].map(([key, label, min, max]) =>
          <label key={key} className="portrait-control small">{t(label)}
            <input type="range" min={min} max={max} step="0.005" value={crop[key]}
              disabled={busy || min === max || (key === "x" && w <= side) || (key === "y" && h <= side)}
              onChange={e => setCrop({ ...crop, [key]: Number(e.target.value) })} />
          </label>)}
      </>}
      <div className="row">
        <Button type="button" variant="primary" disabled={invalid || !dimensions} loading={busy} onClick={() => save(photo, crop)}>{t("Saqlash")}</Button>
        <Button type="button" disabled={busy} onClick={cancel}>{t("Bekor qilish")}</Button>
      </div>
    </div>
  </Modal>;
}


function PortraitEditor({ profile, onChange }) {
  const [pendingPhoto, setPendingPhoto] = useState(null);
  const t = useT();
  const file = useRef(null);
  const [busy, run] = useAsync();
  const update = (photo, crop) => run(async () => {
    const url = "/lawyer/profile/portrait/";
    if (!photo) return onChange(await del(url));
    if (photo.size > 5 * 1024 * 1024) throw new Error(t("Rasm hajmi 5 MB dan oshmasligi kerak."));
    const body = new FormData();
    body.append("photo", photo);
    for (const key of ["x", "y", "zoom"]) body.append(key, String(crop[key]));
    onChange(await post(url, body));
    setPendingPhoto(null);
  }, t(photo ? "Profil rasmi saqlandi" : "Profil rasmi olib tashlandi")).catch(() => {});
  return <>
    {pendingPhoto && <PortraitCrop photo={pendingPhoto} busy={busy} cancel={() => setPendingPhoto(null)} save={update} />}
    <Panel pad className="lawyer-photo-editor">
    <LawyerAvatar provider={profile} size={88} />
    <div className="stack" style={{ "--gap": "8px" }}>
      <b>{t("Profil rasmi")}</b>
      <div className="small muted">{t("JPG, PNG yoki WebP · 5 MB gacha · kamida 100 × 100 piksel.")}</div>
      <div className="small muted">{t("Tasdiqlangan profildagi rasm hammaga ko‘rinadi.")}</div>
      <input hidden type="file" ref={file} accept="image/jpeg,image/png,image/webp"
        onChange={e => {
          const photo = e.target.files?.[0];
          e.target.value = "";
          if (photo) setPendingPhoto(photo);
        }} />
      <div className="row">
        <Button type="button" size="sm" variant="primary" disabled={busy} onClick={() => file.current?.click()}>
          {t(profile.photo_url ? "Rasmni almashtirish" : "Rasm yuklash")}
        </Button>
        {profile.photo_url && <Button type="button" size="sm" disabled={busy} onClick={() => update(null)}>
          {t("Rasmni olib tashlash")}
        </Button>}
      </div>
    </div>
  </Panel></>;
}

export function LawyerProfileEdit() {
  const t = useT();
  const { data, reload, setData } = useApi("/lawyer/profile/");
  const [f, setF] = useState(null);
  const [busy, run] = useAsync();
  const p = f || data;
  if (!p) return <Loading rows={6} />;
  const set = (k, v) => setF({ ...p, [k]: v });
  const toggle = (k, v) => set(k, p[k].includes(v) ? p[k].filter((x) => x !== v) : [...p[k], v]);
  return (
    <div className="stack" style={{ "--gap": "20px", maxWidth: 880 }}>
      <PageHead title={t("Profil va tekshiruv")}>{t("Litsenziya reestrda tekshiriladi va har 30 kunda qayta tasdiqlanadi.")}</PageHead>
      <PortraitEditor profile={data} onChange={setData} />
      <Panel pad className="row between">
        <div><b>{t("Holat")}: {t(st(data.status))}</b><div className="small muted">{t(data.status_note)}</div><div className="xs muted">{t("Oferta")}: {data.oferta_accepted_at ? d(data.oferta_accepted_at) : t("qabul qilinmagan")}</div></div>
        <div className="row">
          {!data.oferta_accepted_at && <Button onClick={() => run(async () => { await post("/lawyer/oferta/"); reload(); }, t("Oferta qabul qilindi"))}>{t("Oferta va etika qoidalarini qabul qilish")}</Button>}
          {["draft", "rejected"].includes(data.status) && <Button variant="primary" icon={ShieldCheck} loading={busy} onClick={() => run(async () => { await post("/lawyer/profile/submit/"); reload(); }, t("Tekshiruvga yuborildi"))}>{t("Tekshiruvga yuborish")}</Button>}
        </div>
      </Panel>
      <Panel pad className="stack">
        <div className="row"><Field label={t("Litsenziya raqami")}><input className="input" value={p.license_no} onChange={(e) => set("license_no", e.target.value)} /></Field>
          <Field label={t("Guvohnoma raqami")}><input className="input" value={p.certificate_no} onChange={(e) => set("certificate_no", e.target.value)} /></Field></div>
        <Field label={t("Qisqa tavsif")}><input className="input" value={p.headline} onChange={(e) => set("headline", e.target.value)} /></Field>
        <Field label={t("Batafsil")}><textarea className="textarea" value={p.bio} onChange={(e) => set("bio", e.target.value)} /></Field>
        <div className="small" style={{ fontWeight: 500 }}>{t("Ixtisoslik")}</div>
        <div className="row">{Object.entries(AREAS).filter(([k]) => k !== "general").map(([k, v]) => <label key={k} className="check"><input type="checkbox" checked={p.areas.includes(k)} onChange={() => toggle("areas", k)} />{t(v)}</label>)}</div>
        <div className="row">{Object.entries(LANGS).map(([k, v]) => <label key={k} className="check"><input type="checkbox" checked={p.langs.includes(k)} onChange={() => toggle("langs", k)} />{t(v)}</label>)}</div>
        <div className="row"><Field label={t("Tajriba (yil)")}><input className="input" value={p.experience_years} onChange={(e) => set("experience_years", Number(e.target.value) || 0)} /></Field>
          <Field label={t("Ochiq telefon")}><input className="input" value={p.phone_public} onChange={(e) => set("phone_public", e.target.value)} /></Field></div>
        <label className="check"><input type="checkbox" checked={p.accepts_urgent} onChange={(e) => set("accepts_urgent", e.target.checked)} />{t("Shoshilinch (U3) holatlarni qabul qilaman")}</label>
        <div><Button variant="primary" loading={busy} onClick={() => run(async () => { const { photo_url, is_demo, ...fields } = p; await put("/lawyer/profile/", fields); setF(null); reload(); }, t("Saqlandi"))}>{t("Saqlash")}</Button></div>
      </Panel>
    </div>
  );
}

export function Formation() {
  const t = useT();
  const { data } = useApi("/formation/");
  if (!data) return <Loading />;
  return (
    <div className="stack">
      <PageHead title={data.name}>{t("Advokatlik tuzilmasi: advokatlar, yuklama va merchant hisoblari.")}</PageHead>
      <div className="row">{(data.merchant || []).map((m) => <Badge key={m} tone="blue">{m}</Badge>)}</div>
      <Panel><div className="table-wrap"><table className="t"><thead><tr><th>{t("Advokat")}</th><th>{t("Holat")}</th><th>{t("Kelgusi")}</th><th>{t("Bo'sh slot")}</th></tr></thead>
        <tbody>{data.lawyers.map((l) => <tr key={l.id}><td>{l.name}</td><td><Badge tone={l.status === "verified" ? "ok" : "warn"}>{t(st(l.status))}</Badge></td><td>{l.upcoming}</td><td>{l.free_slots}</td></tr>)}</tbody></table></div></Panel>
    </div>
  );
}
