import { useState } from "react";
import { Link } from "react-router-dom";
import { CheckCircle2, FlaskConical, Play, Plus, Rocket, ShieldCheck, XCircle } from "lucide-react";
import { Badge, Button, Empty, Field, Loading, Meter, Metric, Modal, Note, PageHead, Panel, Tabs, useAsync } from "../../components/ui";
import { api, patch, post } from "../../lib/api";
import { useApi } from "../../lib/hooks";
import { useT } from "../../lib/i18n";
import { AREAS, d, dt, money, st } from "../../lib/format";

const pct = (v) => (v === null || v === undefined ? "—" : `${(v * 100).toFixed(1)}%`);

/* ------------------------------------------------------------ BIZNES */
function Tr({ s }) { return useT()(s); }

export function BizHome() {
  const t = useT();
  const { data, loading, error } = useApi("/org/dashboard/");
  if (loading) return <Loading rows={6} />;
  if (error) return <Empty title={t("Biznes kabineti topilmadi")}>{t("Tashkilot yaratilmagan yoki siz a'zo emassiz.")}</Empty>;
  const r = data.risk_map;
  return (
    <div className="stack" style={{ "--gap": "22px" }}>
      <PageHead title={data.org}>{t("Shartnomalar va yaqin muddatlar.")}</PageHead>
      <div className="grid g4">
        <Metric value={data.contracts} label={t("shartnoma")} />
        <Metric value={data.by_status.active} label={t("amalda")} />
        <Metric value={data.pending_my_approval} label={t("sizdan kelishuv kutilmoqda")} tone={data.pending_my_approval ? "warn" : undefined} />
        <Metric value={data.obligations_30d.length} label={t("30 kunlik majburiyat")} />
      </div>
      <div className="grid g2" style={{ "--gap": "20px", alignItems: "start" }}>
        <Panel title={t("Xavf xaritasi")}>
          <div className="panel-body stack">
            {[["high", "Yuqori", "danger"], ["medium", "O'rta", "warn"], ["low", "Past", "ok"], ["unknown", "Baholanmagan", ""]].map(([k, l, tone]) => (
              <div key={k} className="row" style={{ "--gap": "12px" }}><span style={{ width: 110 }} className="small">{t(l)}</span>
                <div className="grow"><Meter value={r[k]} max={Math.max(1, data.contracts)} ok={tone === "ok"} /></div><b className="num">{r[k]}</b></div>
            ))}
          </div>
        </Panel>
        <Panel title={t("Avtouzayish va tugash")}>
          <div className="list">
            {data.renewals.map((x) => <div key={`r${x.id}`} className="list-item"><Badge tone="warn">{t("uzayadi")}</Badge><div className="grow small">{x.title}<div className="xs muted">{x.message}</div></div><span className="small">{d(x.notice_by)}</span></div>)}
            {data.expiring.map((x) => <div key={`e${x.id}`} className="list-item"><Badge>{x.days_left} {t("kun")}</Badge><div className="grow small">{x.title}</div><span className="small">{d(x.end_date)}</span></div>)}
            {data.renewals.length + data.expiring.length === 0 && <p className="small muted" style={{ padding: 20 }}>{t("Yaqin 60 kunda o'zgarish yo'q.")}</p>}
          </div>
        </Panel>
      </div>
      <Panel title={t("Yaqin majburiyatlar")}>
        <div className="table-wrap"><table className="t"><thead><tr><th>{t("Sana")}</th><th>{t("Shartnoma")}</th><th>{t("Majburiyat")}</th><th>{t("Summa")}</th></tr></thead>
          <tbody>{data.obligations_30d.map((o) => <tr key={o.id}><td className="nowrap">{d(o.due_date)}</td><td>{o.contract}</td><td>{o.action}</td><td className="num">{o.amount}</td></tr>)}</tbody></table></div>
      </Panel>
      <p className="xs muted">{t(data.note)}</p>
    </div>
  );
}

export function Contracts() {
  const t = useT();
  const { data, reload } = useApi("/org/contracts/");
  const members = useApi("/org/members/");
  const docs = useApi("/documents/");
  const [busy, run] = useAsync();
  const [f, setF] = useState(null);
  const [route, setRoute] = useState(null);
  const ST = { draft: "Qoralama", review: "Kelishuvda", approved: "Tasdiqlangan", active: "Amalda", expired: "Tugagan", terminated: "Bekor qilingan" };
  return (
    <div className="stack">
      <PageHead title={t("Shartnomalar reyestri")} action={<Button variant="primary" icon={Plus} onClick={() => setF({ title: "", counterparty: "", value: "", start_date: "", end_date: "", auto_renewal: false, notice_days: 30, status: "draft", document: "" })}>{t("Shartnoma qo'shish")}</Button>}>
        {t("Hujjat biriktirilsa, muddatlar o'zi qo'shiladi.")}
      </PageHead>
      <Panel><div className="table-wrap"><table className="t">
        <thead><tr><th>{t("Shartnoma")}</th><th>{t("Kontragent")}</th><th>{t("Summa")}</th><th>{t("Muddat")}</th><th>{t("Holat")}</th><th>{t("Xavf")}</th><th /></tr></thead>
        <tbody>{(data || []).map((c) => (
          <tr key={c.id}>
            <td><b>{c.title}</b>{c.auto_renewal && <div className="xs muted">{t("avtouzayish")}, {c.notice_days} {t("kun oldin ogohlantirish")}</div>}</td>
            <td>{c.counterparty}</td><td className="num nowrap">{money(c.value)}</td>
            <td className="nowrap small">{c.start_date ? d(c.start_date) : "—"} — {c.end_date ? d(c.end_date) : "—"}{c.days_left !== null && c.days_left !== undefined ? <div className="xs muted">{c.days_left} {t("kun")}</div> : null}</td>
            <td><Badge tone={c.status === "active" ? "ok" : c.status === "review" ? "warn" : ""}>{t(ST[c.status] || c.status)}</Badge>
              {c.approvals?.map((a) => <div key={a.id} className="xs muted">{a.step}. {a.approver}: {t(st(a.decision))}</div>)}</td>
            <td>{c.risk_level ? <Badge tone={{ high: "danger", medium: "warn", low: "ok" }[c.risk_level]}>{t(c.risk_level)}</Badge> : "—"}</td>
            <td className="nowrap">
              {c.status === "draft" && <Button size="sm" onClick={() => setRoute({ id: c.id, approvers: [] })}>{t("Kelishuvga")}</Button>}
              {c.approvals?.some((a) => a.decision === "pending") && <>
                <Button size="sm" variant="primary" onClick={() => run(async () => { await patch(`/org/contracts/${c.id}/approvals/`, { decision: "approved" }); reload(); }, t("Tasdiqlandi"))}>{t("Tasdiqlash")}</Button>
                <Button size="sm" variant="ghost" onClick={() => run(async () => { await patch(`/org/contracts/${c.id}/approvals/`, { decision: "changes", comment: "O'zgartirish kerak" }); reload(); })}>{t("O'zgartirish")}</Button></>}
            </td>
          </tr>
        ))}</tbody></table></div>
        {(data || []).length === 0 && <Empty title={t("Shartnoma yo'q")} />}
      </Panel>
      <Modal open={!!f} onClose={() => setF(null)} title={t("Yangi shartnoma")}>
        {f && <form className="stack" onSubmit={(e) => { e.preventDefault(); run(async () => { await post("/org/contracts/", { ...f, value: f.value ? Number(f.value) : null, document: f.document || null, start_date: f.start_date || null, end_date: f.end_date || null }); setF(null); reload(); }, t("Qo'shildi")); }}>
          <Field label={t("Nomi")}><input className="input" required value={f.title} onChange={(e) => setF({ ...f, title: e.target.value })} /></Field>
          <Field label={t("Kontragent")}><input className="input" required value={f.counterparty} onChange={(e) => setF({ ...f, counterparty: e.target.value })} /></Field>
          <div className="row"><Field label={t("Summa")}><input className="input" inputMode="numeric" value={f.value} onChange={(e) => setF({ ...f, value: e.target.value.replace(/\D/g, "") })} /></Field>
            <Field label={t("Ogohlantirish (kun)")}><input className="input" value={f.notice_days} onChange={(e) => setF({ ...f, notice_days: Number(e.target.value) || 0 })} /></Field></div>
          <div className="row"><Field label={t("Boshlanish")}><input type="date" className="input" value={f.start_date} onChange={(e) => setF({ ...f, start_date: e.target.value })} /></Field>
            <Field label={t("Tugash")}><input type="date" className="input" value={f.end_date} onChange={(e) => setF({ ...f, end_date: e.target.value })} /></Field></div>
          <Field label={t("Hujjat (tahlil qilingan)")}><select className="select" value={f.document} onChange={(e) => setF({ ...f, document: e.target.value })}><option value="">—</option>{(docs.data?.results || []).map((x) => <option key={x.id} value={x.id}>{x.title}</option>)}</select></Field>
          <label className="check"><input type="checkbox" checked={f.auto_renewal} onChange={(e) => setF({ ...f, auto_renewal: e.target.checked })} />{t("Avtomatik uzayadi")}</label>
          <Button variant="primary" loading={busy}>{t("Saqlash")}</Button>
        </form>}
      </Modal>
      <Modal open={!!route} onClose={() => setRoute(null)} title={t("Kelishuv marshruti")}>
        {route && <div className="stack">
          <p className="small muted">{t("Tasdiqlovchilarni tartib bilan belgilang.")}</p>
          {(members.data || []).filter((m) => m.status === "active").map((m) => <label key={m.id} className="check"><input type="checkbox" checked={route.approvers.includes(m.id)} onChange={() => setRoute({ ...route, approvers: route.approvers.includes(m.id) ? route.approvers.filter((x) => x !== m.id) : [...route.approvers, m.id] })} />{m.name} · {t(m.role_label)}</label>)}
          <Button variant="primary" loading={busy} disabled={!route.approvers.length} onClick={() => run(async () => { await post(`/org/contracts/${route.id}/approvals/`, { approvers: route.approvers }); setRoute(null); reload(); }, t("Kelishuvga yuborildi"))}>{t("Yuborish")}</Button>
        </div>}
      </Modal>
    </div>
  );
}

export function Team() {
  const t = useT();
  const members = useApi("/org/members/");
  const hours = useApi("/org/hours/");
  const [busy, run] = useAsync();
  const [inv, setInv] = useState({ phone: "+998", role: "viewer" });
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Jamoa va advokat soatlari")} />
      <div className="grid g2" style={{ "--gap": "20px", alignItems: "start" }}>
        <Panel title={t("Jamoa a'zolari")}>
          <div className="list">{(members.data || []).map((m) => <div key={m.id} className="list-item"><div className="grow"><b>{m.name}</b><div className="xs muted">{m.phone}</div></div><Badge>{t(m.role_label)}</Badge>{m.status === "invited" && <Badge tone="warn">{t("taklif qilingan")}</Badge>}</div>)}</div>
          <form className="panel-body row" style={{ borderTop: "1px solid var(--rule)" }} onSubmit={(e) => { e.preventDefault(); run(async () => { await post("/org/members/", inv); members.reload(); }, t("Taklif yuborildi")); }}>
            <input className="input grow" value={inv.phone} onChange={(e) => setInv({ ...inv, phone: e.target.value })} />
            <select className="select" style={{ width: 140 }} value={inv.role} onChange={(e) => setInv({ ...inv, role: e.target.value })}>{[["admin", "Admin"], ["lawyer", "Yurist"], ["manager", "Menejer"], ["viewer", "Kuzatuvchi"]].map(([k, l]) => <option key={k} value={k}>{t(l)}</option>)}</select>
            <Button loading={busy}>{t("Taklif")}</Button>
          </form>
        </Panel>
        <Panel title={t("Advokat soatlari paketi")}>
          <div className="panel-body stack">{(hours.data || []).map((h) => (
            <div key={h.id} className="stack" style={{ "--gap": "6px" }}><div className="row between"><b>{h.lawyer}</b><span className="small">{h.hours_used} / {h.hours_total} {t("soat")}</span></div>
              <Meter value={h.hours_used} max={h.hours_total} /><span className="xs muted">{t("amal qiladi")} {d(h.period_end)} {t("gacha")}</span></div>
          ))}{(hours.data || []).length === 0 && <p className="small muted">{t("Paket yo'q.")} <Link to="/app/lawyers?area=business">{t("Advokat tanlash")}</Link></p>}</div>
        </Panel>
      </div>
    </div>
  );
}

/* ------------------------------------------------------------ MODERATOR / ADMIN */
export function StaffHome() {
  const t = useT();
  const { data } = useApi("/admin/stats/");
  if (!data) return <Loading rows={6} />;
  const e = data.eval?.metrics || {};
  return (
    <div className="stack" style={{ "--gap": "22px" }}>
      <PageHead title={t("Platforma ko'rsatkichlari")}>{t("Asosiy ko'rsatkich: javob olib, keyingi qadamni bajarganlar (hafta).")}</PageHead>
      <div className="grid g4">
        <Metric value={data.north_star_weekly} label={t("North Star (hafta)")} />
        <Metric value={data.users} label={t("foydalanuvchi")} />
        <Metric value={`${data.lawyers_verified} / ${data.lawyers_pending}`} label={t("tasdiqlangan / tekshiruvda advokat")} />
        <Metric value={data.disputes_open} label={t("ochiq nizo")} tone={data.disputes_open ? "danger" : undefined} />
        <Metric value={pct(data.triage_to_booking)} label={t("savoldan bronga konversiya")} />
        <Metric value={pct(data.booking_quality)} label={t("muammosiz konsultatsiya")} />
        <Metric value={pct(data.dispute_rate)} label={t("nizo ulushi")} />
        <Metric value={`${data.law_update_lag_hours ?? "—"} ${t("soat")}`} label={t("qonun bazasi kechikishi")} />
      </div>
      <div className="grid g2" style={{ "--gap": "20px" }}>
        <Panel title={t("AI (7 kun)")}><div className="panel-body grid g2">
          <div><div className="serif" style={{ fontSize: 26, fontWeight: 700 }}>{data.ai_week.calls}</div><div className="small muted">{t("chaqiruv")} · {t("Dasturiy model")} {data.ai_week.llm_calls}</div></div>
          <div><div className="serif" style={{ fontSize: 26, fontWeight: 700 }}>{data.ai_week.avg_latency_ms} {t("ms")}</div><div className="small muted">{t("o'rtacha kechikish")}</div></div>
          <div><div className="serif" style={{ fontSize: 26, fontWeight: 700 }}>{data.ai_week.policy_refusals}</div><div className="small muted">{t("siyosat bo'yicha rad")}</div></div>
          <div><div className="serif" style={{ fontSize: 26, fontWeight: 700 }}>{data.feedback_errors_new}</div><div className="small muted">{t("yangi xato xabari")}</div></div>
        </div></Panel>
        <Panel title={t("Oxirgi sifat baholash")} action={data.eval?.passed ? <Badge tone="ok">{t("o'tdi")}</Badge> : <Badge tone="danger">{t("o'tmadi")}</Badge>}>
          <div className="panel-body stack" style={{ "--gap": "10px" }}>
            {[["Sitata", e.citation_accuracy], ["U3 recall", e.u3_recall], ["Rad etish", e.refusal_pass], ["Manba topilmadi", e.not_found_pass], ["Soha", e.area_accuracy]].map(([l, v]) => (
              <div key={l} className="row" style={{ "--gap": "10px" }}><span className="small" style={{ width: 130 }}>{t(l)}</span><div className="grow"><Meter value={v || 0} ok={(v || 0) >= .95} /></div><b className="num small">{pct(v)}</b></div>
            ))}
          </div>
        </Panel>
      </div>
    </div>
  );
}

export function Verifications() {
  const t = useT();
  const { data, reload } = useApi("/admin/verifications/");
  const [busy, run] = useAsync();
  const [note, setNote] = useState({});
  const decide = (id, decision) => run(async () => { await post(`/admin/verifications/${id}/decision/`, { decision, note: note[id] || "" }); reload(); }, t("Qaror saqlandi"));
  return (
    <div className="stack">
      <PageHead title={t("Advokatlarni tekshirish")}>{t("Litsenziya e-advokat.uz reestrida tekshiriladi.")}</PageHead>
      <Panel><div className="list">
        {(data || []).length === 0 && <Empty icon={ShieldCheck} title={t("Navbat bo'sh")} />}
        {(data || []).map((p) => (
          <div key={p.id} className="stack" style={{ padding: "16px 20px", "--gap": "8px" }}>
            <div className="row between"><div><b>{p.name}</b> <span className="muted small">{p.phone}</span><div className="small muted">{p.license_no} · {t(p.provider_type)} · {p.areas.map((a) => t(AREAS[a] || a)).join(", ")} · {t("oferta")}: {p.oferta ? "✓" : "—"}</div></div><Badge tone="warn">{t(st(p.status))}</Badge></div>
            {p.checks.map((c, i) => <div key={i} className="small"><Badge tone={c.result === "active" ? "ok" : "danger"}>{t(c.source)}: {t(c.result)}</Badge> <span className="muted">{dt(c.at)} {c.note}</span></div>)}
            <div className="row"><input className="input grow" placeholder={t("Izoh")} value={note[p.id] || ""} onChange={(e) => setNote({ ...note, [p.id]: e.target.value })} />
              <Button variant="primary" icon={CheckCircle2} loading={busy} onClick={() => decide(p.id, "verify")}>{t("Tasdiqlash")}</Button>
              <Button icon={XCircle} onClick={() => decide(p.id, "reject")}>{t("Rad etish")}</Button>
              <Button variant="danger-outline" onClick={() => decide(p.id, "suspend")}>{t("To'xtatish")}</Button></div>
          </div>
        ))}
      </div></Panel>
    </div>
  );
}

export function ReviewsModeration() {
  const t = useT();
  const { data, reload } = useApi("/admin/reviews/");
  const [busy, run] = useAsync();
  const act = (id, target, decision) => run(async () => { await post(`/admin/reviews/${id}/decision/`, { target, decision }); reload(); }, t("Saqlandi"));
  return (
    <div className="stack">
      <PageHead title={t("Sharhlar moderatsiyasi")}>{t("Shubhali sharhlar belgilangan.")}</PageHead>
      <Panel><div className="list">
        {(data || []).length === 0 && <Empty title={t("Navbat bo'sh")} />}
        {(data || []).map((r) => (
          <div key={r.id} className="stack" style={{ padding: "16px 20px", "--gap": "6px" }}>
            <div className="row between"><span><b>{r.provider}</b> ← {r.client}</span><b>{"★".repeat(r.score)}</b></div>
            <p>{r.text}</p>
            {r.fraud?.length > 0 && <Note tone="warn">{r.fraud.map((value) => t(value)).join(", ")}</Note>}
            {r.status === "pending" && <div className="row"><Button size="sm" variant="primary" loading={busy} onClick={() => act(r.id, "review", "publish")}>{t("E'lon qilish")}</Button><Button size="sm" onClick={() => act(r.id, "review", "reject")}>{t("Rad etish")}</Button></div>}
            {r.reply && r.reply_status === "pending" && <div className="row"><span className="small grow">{t("Advokat javobi")}: {r.reply}</span><Button size="sm" variant="primary" onClick={() => act(r.id, "reply", "publish")}>{t("Javobni e'lon qilish")}</Button><Button size="sm" onClick={() => act(r.id, "reply", "reject")}>{t("Rad")}</Button></div>}
          </div>
        ))}
      </div></Panel>
    </div>
  );
}

export function DisputesAdmin() {
  const t = useT();
  const { data, reload } = useApi("/admin/disputes/");
  const [busy, run] = useAsync();
  const [text, setText] = useState({});
  return (
    <div className="stack">
      <PageHead title={t("Nizolar")}>{t("Har nizo 3 ish kunida ko'rib chiqiladi. Qaror va asos ikki tomonga ham yuboriladi.")}</PageHead>
      <Panel><div className="list">
        {(data || []).length === 0 && <Empty title={t("Ochiq nizo yo'q")} />}
        {(data || []).map((x) => (
          <div key={x.id} className="stack" style={{ padding: "16px 20px", "--gap": "6px" }}>
            <div className="row between"><b>#{x.booking} · {t(x.reason)}</b><span className="small muted">{t("muddat")}: {d(x.due_at)}</span></div>
            <p className="small">{x.description}</p>
            {x.status === "open" ? <><textarea className="textarea" placeholder={t("Qaror asosi")} value={text[x.id] || ""} onChange={(e) => setText({ ...text, [x.id]: e.target.value })} />
              <div className="row">{[["refund_full", "To'liq qaytarish"], ["refund_partial", "Qisman (50%)"], ["rejected", "Rad etish"]].map(([k, l]) => <Button key={k} size="sm" loading={busy} onClick={() => run(async () => { await post(`/admin/disputes/${x.id}/decision/`, { decision: k, text: text[x.id] || "", percent: 50 }); reload(); }, t("Qaror saqlandi"))}>{t(l)}</Button>)}</div></>
              : <Badge tone="ok">{t(x.decision)}</Badge>}
          </div>
        ))}
      </div></Panel>
    </div>
  );
}

function SimpleTable({ title, intro, path, cols, actions }) {
  const t = useT();
  const { data, loading, reload } = useApi(path);
  const rows = Array.isArray(data) ? data : data?.results || [];
  return (
    <div className="stack">
      <PageHead title={t(title)}>{intro && t(intro)}</PageHead>
      <Panel>{loading && <Loading />}
        <div className="table-wrap"><table className="t"><thead><tr>{cols.map(([, l]) => <th key={l}>{t(l)}</th>)}{actions && <th />}</tr></thead>
          <tbody>{rows.map((r, i) => <tr key={r.id || i}>{cols.map(([k, l, fmt]) => <td key={l}>{fmt ? fmt(r[k], r) : ["role", "plan", "status", "kind", "object_type", "confidence", "feature", "action"].includes(k) ? t(String(r[k] ?? "—")) : String(r[k] ?? "—")}</td>)}{actions && <td className="nowrap">{actions(r, reload)}</td>}</tr>)}</tbody></table></div>
        {!loading && rows.length === 0 && <Empty title={t("Yozuv yo'q")} />}
      </Panel>
    </div>
  );
}

export const Fraud = () => <SimpleTable title="Firibgarlik signallari" intro="Soxta sharh, takroriy to'lov va shubhali profil belgilari." path="/admin/fraud/"
  cols={[["kind", "Tur"], ["object_type", "Obyekt"], ["score", "Ball"], ["details", "Tafsilot", (v) => <span className="xs">{JSON.stringify(v)}</span>], ["status", "Holat"], ["created_at", "Sana", (v) => dt(v)]]}
  actions={(r, reload) => r.status === "open" && <><button className="btn sm" onClick={async () => { await api(`/admin/fraud/${r.id}/`, { method: "POST", body: { status: "confirmed" } }); reload(); }}><Tr s="Tasdiq" /></button> <button className="btn sm ghost" onClick={async () => { await api(`/admin/fraud/${r.id}/`, { method: "POST", body: { status: "dismissed" } }); reload(); }}><Tr s="Yopish" /></button></>} />;
export const AIOutputs = () => <SimpleTable title="AI loglari" intro="Shaxsiy ma'lumotlar maskalangan holda saqlanadi." path="/admin/ai-outputs/"
  cols={[["created_at", "Vaqt", (v) => dt(v)], ["feature", "Funksiya"], ["model", "Model"], ["input_masked", "Kirish (maskalangan)", (v) => <span className="small">{String(v).slice(0, 140)}</span>], ["confidence", "Ishonch"], ["flags", "Bayroqlar", (v) => (v || []).map((f) => <Badge key={f} tone="warn"><Tr s={f} /></Badge>)], ["latency_ms", "ms"]]} />;
export const Users = () => <SimpleTable title="Foydalanuvchilar" path="/admin/users/"
  cols={[["name", "Ism"], ["phone", "Telefon"], ["role", "Rol"], ["plan", "Tarif"], ["totp", "2FA", (v) => (v ? "✓" : "—")], ["is_active", "Faol", (v) => (v ? "✓" : "—")], ["joined", "Qo'shilgan", (v) => d(v)]]} />;
export const Audit = () => <SimpleTable title="Audit jurnali" intro="Faqat qo'shiladi, o'zgartirilmaydi va o'chirilmaydi." path="/admin/audit/"
  cols={[["at", "Vaqt", (v) => dt(v)], ["actor", "Kim"], ["action", "Amal"], ["object", "Obyekt"], ["summary", "Tavsif"], ["ip", "IP"]]} />;

export function Releases() {
  const t = useT();
  const { data, reload } = useApi("/admin/releases/");
  const [busy, run] = useAsync();
  return (
    <div className="stack">
      <PageHead title={t("Model relizlari")} action={<Button variant="primary" icon={Rocket} loading={busy} onClick={() => run(async () => { await post("/admin/releases/", { model: "rules-v1", prompt_version: "p1", note: "Reliz" }); reload(); }, t("Reliz yaratildi"))}>{t("Reliz qilish")}</Button>}>
        {t("Reliz faqat baholashdan o'tgan bo'lsa ruxsat etiladi.")}
      </PageHead>
      <Panel><div className="list">{(data || []).map((r) => <div key={r.id} className="list-item"><Rocket size={18} /><div className="grow"><b>{r.model}</b> · {r.prompt_version}<div className="xs muted">{dt(r.created_at)} · {r.note}</div></div><Badge tone={r.status === "production" ? "ok" : r.status === "blocked" ? "danger" : ""}>{t(r.status)}</Badge></div>)}
        {(data || []).length === 0 && <Empty title={t("Reliz yo'q")} />}</div></Panel>
    </div>
  );
}

/* ------------------------------------------------------------ LEGAL QA */
export function QAQueue() {
  const t = useT();
  const { data, reload } = useApi("/qa/review-queue/");
  const [busy, run] = useAsync();
  if (!data) return <Loading rows={5} />;
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Ko'rib chiqish navbati")}>{t("Tekshiruv kutayotgan javoblar, shablonlar va qoidalar.")}</PageHead>
      <div className="grid g4">
        <Metric value={data.law_changes.length} label={t("qonun o'zgarishi")} /><Metric value={data.answers.length} label={t("qayta ko'riladigan javob")} />
        <Metric value={data.templates.length + data.rules.length} label={t("tasdiqlanmagan qoralama")} /><Metric value={data.feedback.length} label={t("xato xabari")} />
      </div>
      <Panel title={t("Xato xabarlari")}><div className="list">{data.feedback.map((f) => (
        <div key={f.id} className="list-item"><div className="grow small"><b>{t("Xato xabari")}</b> · {f.comment || "—"}<div className="xs muted">{t("javob")} #{f.message} · {dt(f.created_at)}</div></div>
          <Button size="sm" loading={busy} onClick={() => run(async () => { await post("/qa/review-queue/", { feedback: f.id }); reload(); })}>{t("Ko'rildi")}</Button></div>))}
        {data.feedback.length === 0 && <p className="small muted" style={{ padding: 16 }}>{t("Yangi xabar yo'q.")}</p>}</div></Panel>
      <Panel title={t("Qayta ko'rilmoqda")}><div className="list">{data.answers.map((a) => (
        <div key={a.id} className="list-item"><div className="grow small"><Link to={`/app/navigator/${a.conversation_id}`}>{t("Suhbat")} #{a.conversation_id}</Link> · {t("javob")} #{a.id}</div>
          <Button size="sm" loading={busy} onClick={() => run(async () => { await post("/qa/review-queue/", { message: a.id, confidence: "partial" }); reload(); })}>{t("Tekshirildi")}</Button></div>))}
        {data.answers.length === 0 && <p className="small muted" style={{ padding: 16 }}>{t("Yo'q.")}</p>}</div></Panel>
      <Panel title={t("Qonun o'zgarishlari")}><div className="list">{data.law_changes.map((c) => <div key={c.id} className="list-item small">{c.act} · {c.summary} · {d(c.detected_at)}</div>)}
        {data.law_changes.length === 0 && <p className="small muted" style={{ padding: 16 }}>{t("Yo'q.")}</p>}</div></Panel>
    </div>
  );
}

export function QATemplates() {
  const t = useT();
  const { data, reload } = useApi("/qa/templates/");
  const [busy, run] = useAsync();
  return (
    <div className="stack">
      <PageHead title={t("Shablonlar (legal QA)")}>{t("Foydalanuvchiga faqat tasdiqlangan versiya ko'rinadi.")}</PageHead>
      <Panel><div className="list">{(data || []).map((tp) => (
        <div key={tp.id} className="stack" style={{ padding: "14px 20px", "--gap": "6px" }}>
          <div className="row between"><b>{tp.title}</b><Badge tone="blue">{t(AREAS[tp.area] || tp.area)}</Badge></div>
          {tp.versions.map((v) => <div key={v.id} className="row small" style={{ "--gap": "8px" }}>{t("versiya")} {v.version} <Badge tone={v.status === "approved" ? "ok" : "warn"}>{t(v.status)}</Badge>
            <span className="muted">{v.law_refs.map((r) => r.label).join("; ")}</span>
            {v.status !== "approved" && <Button size="sm" variant="primary" loading={busy} onClick={() => run(async () => { await post(`/qa/templates/versions/${v.id}/approve/`); reload(); }, t("Tasdiqlandi"))}>{t("Tasdiqlash")}</Button>}</div>)}
        </div>))}</div></Panel>
    </div>
  );
}

export function QARules() {
  const t = useT();
  const { data, reload } = useApi("/qa/deadline-rules/");
  const [busy, run] = useAsync();
  return (
    <div className="stack">
      <PageHead title={t("Muddat qoidalari")}>{t("Kalkulyator faqat tasdiqlangan qoida versiyasi bilan sana chiqaradi.")}</PageHead>
      <Panel><div className="table-wrap"><table className="t"><thead><tr><th>{t("Qoida")}</th><th>{t("Muddat")}</th><th>{t("Norma")}</th><th>{t("Versiya")}</th></tr></thead>
        <tbody>{(data || []).map((r) => r.versions.map((v) => (
          <tr key={v.id}><td><b>{r.title}</b><div className="xs muted">{t(r.trigger)}</div></td><td>{v.period} {t(v.unit)}</td><td className="small">{t(v.norm_ref)}</td>
            <td className="nowrap">{t("versiya")} {v.version} <Badge tone={v.status === "approved" ? "ok" : "warn"}>{t(v.status)}</Badge>
              {v.status !== "approved" && <Button size="sm" variant="primary" loading={busy} onClick={() => run(async () => { await post(`/qa/deadline-rules/versions/${v.id}/approve/`); reload(); })}>{t("Tasdiqlash")}</Button>}</td></tr>
        )))}</tbody></table></div></Panel>
    </div>
  );
}

export function QAGolden() {
  const t = useT();
  const { data, reload } = useApi("/qa/golden/");
  const [busy, run] = useAsync();
  const [f, setF] = useState(null);
  return (
    <div className="stack">
      <PageHead title={t("Oltin to'plam")} action={<Button variant="primary" icon={Plus} onClick={() => setF({ question: "", kind: "normal", expected_area: "", expected_urgency: "", expect_refusal: false, expect_not_found: false })}>{t("Savol qo'shish")}</Button>}>
        {t("Advokatlar tasdiqlagan test savollari.")}
      </PageHead>
      <Panel><div className="table-wrap"><table className="t"><thead><tr><th>{t("Savol")}</th><th>{t("Tur")}</th><th>{t("Soha")}</th><th>{t("Kutilgan")}</th></tr></thead>
        <tbody>{(data || []).map((g) => <tr key={g.id}><td>{g.question}</td><td><Badge tone={g.kind === "u3" ? "danger" : g.kind === "normal" ? "" : "warn"}>{t(g.kind)}</Badge></td><td>{t(AREAS[g.expected_area] || g.expected_area || "—")}</td>
          <td className="xs">{g.expected_urgency}{g.expect_refusal ? ` ${t("rad")}` : ""}{g.expect_not_found ? ` ${t("manba yo'q")}` : ""}{g.expected_article_ids.length ? ` ${t("modda")}: ${g.expected_article_ids.join(",")}` : ""}</td></tr>)}</tbody></table></div></Panel>
      <Modal open={!!f} onClose={() => setF(null)} title={t("Yangi oltin savol")}>
        {f && <div className="stack">
          <Field label={t("Savol")}><textarea className="textarea" value={f.question} onChange={(e) => setF({ ...f, question: e.target.value })} /></Field>
          <div className="row"><Field label={t("Tur")}><select className="select" value={f.kind} onChange={(e) => setF({ ...f, kind: e.target.value })}>{["normal", "sourceless", "provocative", "u3", "refusal", "temporal"].map((k) => <option key={k} value={k}>{t(k)}</option>)}</select></Field>
            <Field label={t("Soha")}><select className="select" value={f.expected_area} onChange={(e) => setF({ ...f, expected_area: e.target.value })}><option value="">—</option>{Object.entries(AREAS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select></Field></div>
          <label className="check"><input type="checkbox" checked={f.expect_refusal} onChange={(e) => setF({ ...f, expect_refusal: e.target.checked })} />{t("Rad etilishi kerak")}</label>
          <label className="check"><input type="checkbox" checked={f.expect_not_found} onChange={(e) => setF({ ...f, expect_not_found: e.target.checked })} />{t("«Manba topilmadi» kutiladi")}</label>
          <Button variant="primary" loading={busy} onClick={() => run(async () => { await post("/qa/golden/", { ...f, expected_urgency: f.kind === "u3" ? "U3" : "" }); setF(null); reload(); }, t("Qo'shildi"))}>{t("Saqlash")}</Button>
        </div>}
      </Modal>
    </div>
  );
}

export function QAEvals() {
  const t = useT();
  const { data, reload } = useApi("/qa/eval-runs/");
  const [busy, run] = useAsync();
  return (
    <div className="stack">
      <PageHead title={t("Sifat baholash")} action={<Button variant="primary" icon={Play} loading={busy} onClick={() => run(async () => { await post("/qa/eval-runs/"); reload(); }, t("Baholash yakunlandi"))}>{t("Baholashni ishga tushirish")}</Button>}>
        {t("Mezon: sitata ≥ 98%, manbasiz da'volar ≤ 2%, U3 recall 100%, rad etish 100%, «manba topilmadi» ≥ 95%.")}
      </PageHead>
      <Panel><div className="list">{(data || []).map((r) => (
        <div key={r.id} className="stack" style={{ padding: "14px 20px", "--gap": "6px" }}>
          <div className="row between"><span className="row" style={{ "--gap": "8px" }}><FlaskConical size={18} /><b>{dt(r.created_at)}</b> <span className="small muted">{r.model} · {r.prompt_version} · {r.metrics.items} {t("savol")}</span></span>
            <Badge tone={r.passed ? "ok" : "danger"}>{r.passed ? t("o'tdi") : t("o'tmadi")}</Badge></div>
          <div className="row small" style={{ "--gap": "16px" }}>{Object.entries(r.metrics).filter(([k]) => k !== "items").map(([k, v]) => <span key={k}>{t(k)}: <b>{pct(v)}</b></span>)}</div>
          {r.failures?.length > 0 && <details><summary className="small">{r.failures.length} {t("ta xato")}</summary><pre className="xs">{JSON.stringify(r.failures, null, 1)}</pre></details>}
        </div>))}</div></Panel>
    </div>
  );
}

export function QALaw() {
  const t = useT();
  const acts = useApi("/legal-acts/");
  const changes = useApi("/law-changes/");
  const [f, setF] = useState({ act: "", text: "", url: "", valid_from: "" });
  const [busy, run] = useAsync();
  const [res, setRes] = useState(null);
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Qonun bazasi va import")}>{t("Lex.uz dan yangi tahrirni import qiling — bog'liq javoblar qayta tekshiruvga tushadi.")}</PageHead>
      <Note tone="warn">{t("Demo matnlar rasmiy emas. Ishga chiqishdan oldin rasmiy matnlarni import qiling.")}</Note>
      <div className="grid g2" style={{ "--gap": "20px", alignItems: "start" }}>
        <Panel title={t("Yangi tahrir importi")}><div className="panel-body stack">
          <Field label={t("Akt")}><select className="select" value={f.act} onChange={(e) => setF({ ...f, act: e.target.value })}><option value="">—</option>{(acts.data?.results || []).map((a) => <option key={a.id} value={a.id}>{a.short_title || a.title}</option>)}</select></Field>
          <Field label={t("Lex.uz havolasi (ixtiyoriy)")}><input className="input" value={f.url} onChange={(e) => setF({ ...f, url: e.target.value })} placeholder="https://lex.uz/docs/..." /></Field>
          <Field label={t("yoki matn")} hint={t("«12-modda. Sarlavha» formatida")}><textarea className="textarea" style={{ minHeight: 160 }} value={f.text} onChange={(e) => setF({ ...f, text: e.target.value })} /></Field>
          <Field label={t("Kuchga kirish sanasi")}><input type="date" className="input" value={f.valid_from} onChange={(e) => setF({ ...f, valid_from: e.target.value })} /></Field>
          <Button variant="primary" loading={busy} disabled={!f.act || (!f.text && !f.url)} onClick={() => run(async () => { setRes(await post("/qa/law-import/", f)); changes.reload(); }, t("Import qilindi"))}>{t("Import qilish")}</Button>
          {res && <pre className="xs">{JSON.stringify(res, null, 1)}</pre>}
        </div></Panel>
        <Panel title={t("Bazadagi aktlar")}><div className="list">{(acts.data?.results || []).map((a) => (
          <div key={a.id} className="list-item"><div className="grow small"><b>{a.short_title || a.title}</b><div className="xs muted">{t(AREAS[a.area] || a.area)} · {t(a.kind)}</div></div>{a.is_demo && <Badge tone="warn">{t("demo")}</Badge>}</div>))}</div></Panel>
      </div>
    </div>
  );
}
