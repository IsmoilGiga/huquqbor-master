import { useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { CalendarPlus, Download, FileDiff, FilePlus2, FileText, GitCompare, Send, ShieldAlert, Upload } from "lucide-react";
import { Badge, Button, Empty, ErrorBox, Field, Loading, Modal, Note, PageHead, Panel, Tabs, useAsync, useToast } from "../../components/ui";
import { api, download, idemKey, post } from "../../lib/api";
import { useApi } from "../../lib/hooks";
import { useLang, useT } from "../../lib/i18n";
import ContractReview from "../../components/ContractReview";
import { useAuth } from "../../lib/auth";
import { AREAS, d, money } from "../../lib/format";

const KINDS = { contract: "Shartnoma", order: "Buyruq", claim: "Ariza / talabnoma", court: "Sud hujjati", evidence: "Dalil", other: "Boshqa" };
const SEV = { high: ["Yuqori xavf", "danger"], medium: ["O'rta xavf", "warn"], low: ["Past", ""], info: ["Ma'lumot", ""] };

export function Documents() {
  const t = useT();
  const toast = useToast();
  const go = useNavigate();
  const { data, loading, error, reload } = useApi("/documents/");
  const [kind, setKind] = useState("contract");
  const { lang, script } = useLang();
  const [withGemini, setWithGemini] = useState(false);
  const [pasted, setPasted] = useState("");
  const [over, setOver] = useState(false);
  const [busy, setBusy] = useState(false);
  const input = useRef(null);
  const upload = async (file) => {
    if (!file || busy) return;
    setBusy(true);
    const fd = new FormData(); fd.append("file", file); fd.append("kind", kind); fd.append("title", file.name.replace(/\.[^.]+$/, ""));
    try {
      const doc = await api("/documents/upload/", { method: "POST", body: fd });
      toast(t("Hujjat yuklandi. Tahlil boshlanmoqda…"));
      await post(`/documents/${doc.id}/analyze/`, { gemini: withGemini, language: lang, script }).catch((e) => toast(e.message, "error"));
      go(`/app/documents/${doc.id}`);
    } catch (e) { toast(e.message, "error"); } finally { setBusy(false); reload(); }
  };
  const docs = data?.results || [];
  return (
    <div className="stack" style={{ "--gap": "22px" }}>
      <PageHead title={t("Hujjatlar")} action={<Link to="/app/documents/compare" className="btn"><GitCompare />{t("Ikki versiyani solishtirish")}</Link>}>
        {t("Hujjatni yuklang — xavfli bandlar va muddatlarni ko'rsatamiz.")}
      </PageHead>
      <div className="grid g2" style={{ "--gap": "20px", alignItems: "start" }}>
        <div className="stack">
          <label className="check" style={{alignItems:"flex-start"}}>
            <input type="checkbox" checked={withGemini} disabled={busy} onChange={e => setWithGemini(e.target.checked)} />
            <span><b>{t("Yuklashda Gemini bilan tekshirish")}</b><br />
              <span className="small muted">{t("Tekshirish uchun hujjat matni Google Gemini xizmatiga yuboriladi.")}</span></span>
          </label>
          <div className={`dropzone ${over ? "over" : ""}`} onClick={e => { if (!busy && e.target !== input.current) input.current?.click(); }} role="button" tabIndex={0}
            onKeyDown={(e) => e.key === "Enter" && input.current?.click()}
            onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
            onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]); }}>
            {busy ? <div className="row" style={{ justifyContent: "center" }}><span className="spin" />{t("Yuklanmoqda va tekshirilmoqda…")}</div> : <>
              <Upload size={30} style={{ margin: "0 auto 10px", color: "var(--stamp)" }} />
              <b>{t("Faylni shu yerga tashlang yoki tanlang")}</b>
              <p className="small muted" style={{ marginTop: 6 }}>PDF, DOCX, TXT, JPG, PNG · {t("20 MB gacha, 100 betgacha")} · {t("Skan uchun matnni aniqlash talab etiladi")}</p>
            </>}
            <input ref={input} type="file" hidden accept=".pdf,.docx,.jpg,.jpeg,.png,.txt" onClick={e => e.stopPropagation()} onChange={e => { const f = e.target.files[0]; e.target.value = ""; upload(f); }} />
          </div>
          <details className="panel" style={{padding:16}}>
            <summary style={{cursor:"pointer"}}>{t("Hujjat matnini joylashtirish")}</summary>
            <textarea className="textarea" style={{marginBlock:12, minHeight:160}} value={pasted}
              aria-label={t("Hujjat matnini joylashtirish")} placeholder={t("Matnni shu yerga joylashtiring…")}
              onChange={e => setPasted(e.target.value)} />
            <Button variant="primary" loading={busy} disabled={!pasted.trim()} onClick={() =>
              upload(new File([pasted], t("Hujjat") + ".txt", {type:"text/plain"}))}>{t("Saqlash va tekshirish")}</Button>
          </details>
          <Field label={t("Hujjat turi")}>
            <select className="select" value={kind} onChange={(e) => setKind(e.target.value)}>{Object.entries(KINDS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}</select>
          </Field>
          <Note>{t("Fayllar shifrlanadi. Advokat faqat siz ulashganini ko'radi.")}</Note>
        </div>
        <Panel title={t("Mening hujjatlarim")}>
          {loading && <Loading />}<ErrorBox error={error} retry={reload} />
          {data && docs.length === 0 && <Empty icon={FileText} title={t("Hali hujjat yo'q")}>{t("Hujjatni yuklang yoki matnni joylashtiring.")}</Empty>}
          <div className="list">
            {docs.map((x) => (
              <Link key={x.id} to={`/app/documents/${x.id}`} className="list-item">
                <FileText size={20} color="var(--ink-3)" />
                <div className="grow"><div style={{ fontWeight: 500 }}>{t(x.title)}</div>
                  <div className="xs muted">{t(KINDS[x.kind] || x.kind)} · {x.pages} {t("bet")} · {d(x.created_at)}</div></div>
                {x.status === "rejected" ? <Badge tone="danger">{t("Rad etildi")}</Badge> : x.latest_analysis
                  ? <Badge tone={x.latest_analysis.counts?.high ? "danger" : "ok"}>{x.latest_analysis.counts?.high || 0} {t("yuqori xavf")}</Badge>
                  : <Badge>{t("Tahlil qilinmagan")}</Badge>}
              </Link>
            ))}
          </div>
          {data?.shared_with_me?.length > 0 && <>
            <div className="panel-head" style={{ borderTop: "1px solid var(--rule)" }}><h3>{t("Menga ulashilgan")}</h3></div>
            <div className="list">{data.shared_with_me.map((x) => <Link key={x.id} to={`/app/documents/${x.id}`} className="list-item"><FileText size={18} />{t(x.title)}</Link>)}</div>
          </>}
        </Panel>
      </div>
    </div>
  );
}

export function DocumentDetail() {
  const t = useT();
  const { lang, script } = useLang();
  const { id } = useParams();
  const doc = useApi(`/documents/${id}/`);
  const an = useApi(`/documents/${id}/analysis/`);
  const [busy, run] = useAsync();
  const [sel, setSel] = useState(null);
  const [tab, setTab] = useState("findings");
  const [ob, setOb] = useState(null);
  const [due, setDue] = useState("");
  const textRef = useRef(null);

  const text = doc.data?.text || "";
  const findings = an.data?.findings || [];
  const segments = useMemo(() => {
    const spans = findings.filter((f) => f.span_start >= 0 && f.span_end > f.span_start).sort((a, b) => a.span_start - b.span_start);
    const out = []; let pos = 0;
    for (const f of spans) {
      if (f.span_start < pos) continue;
      out.push({ text: text.slice(pos, f.span_start) });
      out.push({ text: text.slice(f.span_start, f.span_end), f });
      pos = f.span_end;
    }
    out.push({ text: text.slice(pos) });
    return out;
  }, [text, findings]);

  const analyze = (useGemini = false) => run(async () => { const result = await post(`/documents/${id}/analyze/`, { gemini: useGemini === true, language: lang, script }); an.setData(result); setSel(null); }, null).catch(() => {});
  const addToCalendar = () => run(async () => {
    await post(`/documents/${id}/obligations/${ob.id}/calendar/`, { confirm: true, due_date: due || ob.due_date });
    setOb(null); an.reload();
  }, t("Kalendarga qo'shildi"));
  const pick = (f) => { setSel(f.id); document.getElementById(`m${f.id}`)?.scrollIntoView({ behavior: "smooth", block: "center" }); };

  if (doc.loading) return <Loading rows={8} />;
  if (doc.error) return <Empty title={t("Hujjat topilmadi")}>{t("Hujjat o'chirilgan yoki sizga ruxsat berilmagan.")}</Empty>;
  const s = an.data?.summary;
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={doc.data.title} action={<div className="row">
        {!doc.data.shared_via_consent && !!text.trim() && <Button onClick={() => analyze(false)} loading={busy}>{t("Asosiy tekshiruv")}</Button>}
        <Button icon={Download} onClick={async () => { const r = await post(`/documents/${id}/link/`); window.open(r.url, "_blank"); }}>{t("Asl fayl")}</Button>
      </div>}>
        {t(KINDS[doc.data.kind] || doc.data.kind)} · {doc.data.pages} {t("bet")} · {doc.data.filename}
      </PageHead>
      {doc.data.low_confidence_pages?.length > 0 && <Note tone="warn">{t("Skan sifati past sahifalar")}: {doc.data.low_confidence_pages.join(", ")}. {t("Bu sahifalardagi matnni asl hujjat bilan solishtiring.")}</Note>}
      {doc.data.shared_via_consent && <Note>{t("Mijoz ruxsati bilan ochildi. Ko'rganingiz mijozga ko'rinadi.")}</Note>}
      {!text.trim() && <Note tone="warn">{t("Hujjat matni o‘qilmadi. Matnni joylashtiring yoki matnli fayl yuklang.")} <Link to="/app/documents">{t("Hujjat matnini joylashtirish")}</Link></Note>}
      {!doc.data.shared_via_consent && !!text.trim() && <Panel pad>
        <div className="row between"><div><h3>{t("Gemini bilan hujjat tahlili")}</h3>
          <p className="small muted">{t("Tekshirish uchun hujjat matni Google Gemini xizmatiga yuboriladi.")}</p></div>
          <Button variant="primary" loading={busy} onClick={() => analyze(true)}>{t("Gemini bilan tekshirish")}</Button>
        </div>
      </Panel>}
      {busy && <div className="row small" role="status"><span className="spin" />{t("Hujjat tahlil qilinmoqda…")}</div>}
      {s?.review_error && <ContractReview review={{ status: s.review_error }} />}
      {s?.previous_review && <Note>{t("Gemini oldingi tekshiruvining natijasi ko‘rsatilmoqda.")}</Note>}
      <ContractReview review={s?.gemini} />
      {s?.injection && <Note tone="danger" icon={ShieldAlert}>{t("Hujjatda shubhali ko'rsatma topildi — u bajarilmadi.")}</Note>}
      <div className="doc-view">
        <Panel>
          <div className="paper-text" ref={textRef}>
            {segments.map((sg, i) => sg.f
              ? <mark key={i} id={`m${sg.f.id}`} className={`${sg.f.severity === "high" ? "high" : ""} ${sg.f.risk_type === "injection" ? "inj" : ""} ${sel === sg.f.id ? "on" : ""}`}
                onClick={() => setSel(sg.f.id)} title={t(sg.f.title)}>{sg.text}</mark>
              : <span key={i}>{sg.text}</span>)}
          </div>
        </Panel>
        <div className="stack" style={{ position: "sticky", top: 84 }}>
          {s && <div className="grid g3" style={{ "--gap": "8px" }}>
            <div className="panel metric"><div className="v" style={{ color: "var(--danger)" }}>{s.high}</div><div className="l">{t("yuqori xavf")}</div></div>
            <div className="panel metric"><div className="v" style={{ color: "var(--warn)" }}>{s.medium}</div><div className="l">{t("o'rta")}</div></div>
            <div className="panel metric"><div className="v">{s.obligations}</div><div className="l">{t("majburiyat")}</div></div>
          </div>}
          <Panel>
            <div style={{ padding: "0 12px" }}><Tabs value={tab} onChange={setTab} tabs={[["findings", t("Topilmalar"), findings.length], ["obligations", t("Majburiyatlar"), an.data?.obligations?.length]]} /></div>
            {!an.data && !an.loading && !!text.trim() && !doc.data.shared_via_consent && <Empty title={t("Tahlil hali qilinmagan")} action={<Button variant="primary" onClick={() => analyze(false)} loading={busy}>{t("Tahlil qilish")}</Button>} />}
            {tab === "findings" && <div className="list" style={{ maxHeight: "58vh", overflow: "auto" }}>
              {findings.map((f) => (
                <div key={f.id} className={`finding ${sel === f.id ? "on" : ""}`} onClick={() => pick(f)} role="button" tabIndex={0}>
                  <span className={`sev ${f.severity}`} />
                  <div className="stack" style={{ "--gap": "4px" }}>
                    <div className="row between"><b className="small">{t(f.title)}</b><Badge tone={SEV[f.severity]?.[1]}>{t(SEV[f.severity]?.[0] || f.severity)}</Badge></div>
                    {f.clause_ref && <span className="xs muted">{f.clause_ref}-{t("band")} · {f.page}-{t("bet")}</span>}
                    <p className="small">{t(f.explanation)}</p>
                    {f.recommendation && <p className="small" style={{ color: "var(--ok)" }}>{t("Tavsiya")}: {t(f.recommendation)}</p>}
                    {f.norm && <a className="cite" href={f.norm.url} target="_blank" rel="noreferrer">{t(f.norm.label)}{f.norm.is_demo ? ` (${t("demo")})` : ""}</a>}
                  </div>
                </div>
              ))}
            </div>}
            {tab === "obligations" && <div className="list">
              {(an.data?.obligations || []).length === 0 && <p className="small muted" style={{ padding: 16 }}>{t("Muddatli majburiyat topilmadi.")}</p>}
              {(an.data?.obligations || []).map((o) => (
                <div key={o.id} className="list-item" style={{ alignItems: "flex-start" }}>
                  <div className="grow"><b className="small">{o.party}</b><p className="small">{o.action}</p>
                    <span className="xs muted">{o.due_date ? d(o.due_date) : o.due_text}{o.amount ? ` · ${o.amount}` : ""} · {o.clause_ref}-{t("band")}</span></div>
                  {o.added_to_calendar_at ? <Badge tone="ok">{t("Kalendarda")}</Badge>
                    : <Button size="sm" icon={CalendarPlus} onClick={() => { setOb(o); setDue(o.due_date || ""); }}>{t("Kalendarga")}</Button>}
                </div>
              ))}
            </div>}
            {an.data && <p className="xs muted" style={{ padding: "10px 16px" }}>{t(an.data.disclaimer)} · {an.data.duration_ms} {t("ms")}</p>}
          </Panel>
          <SendToLawyer docId={id} />
        </div>
      </div>
      <Modal open={!!ob} onClose={() => setOb(null)} title={t("Kalendarga qo'shishni tasdiqlang")}>
        {ob && <div className="stack">
          <p>{ob.action}</p>
          <Field label={t("Sana")} hint={t("AI ajratgan sanani tekshiring — xato bo'lsa tuzating.")}><input type="date" className="input" value={due} onChange={(e) => setDue(e.target.value)} /></Field>
          <div className="row" style={{ justifyContent: "flex-end" }}><Button onClick={() => setOb(null)}>{t("Bekor qilish")}</Button>
            <Button variant="primary" loading={busy} disabled={!due} onClick={addToCalendar}>{t("Qo'shish")}</Button></div>
        </div>}
      </Modal>
    </div>
  );
}

function SendToLawyer({ docId }) {
  const t = useT();
  const { data } = useApi("/bookings/?active=1");
  const [busy, run] = useAsync();
  const active = (data || []).filter((b) => ["accepted", "reminded", "confirmed"].includes(b.status));
  if (active.length === 0) return null;
  return (
    <Panel pad>
      <div className="small" style={{ fontWeight: 600, marginBottom: 8 }}>{t("Advokatga yuborish")}</div>
      {active.map((b) => (
        <div key={b.id} className="row between" style={{ marginBottom: 6 }}>
          <span className="small">{b.provider.name} · {d(b.slot.start)}</span>
          <Button size="sm" icon={Send} loading={busy} onClick={() => run(() => post(`/bookings/${b.id}/intake-brief/share/`, { file_ids: [Number(docId)], include_brief: true }), t("Ulashildi (rozilik yaratildi)"))}>{t("Ulashish")}</Button>
        </div>
      ))}
    </Panel>
  );
}

export function Compare() {
  const t = useT();
  const { data } = useApi("/documents/");
  const [a, setA] = useState(""); const [b, setB] = useState("");
  const [res, setRes] = useState(null);
  const [busy, run] = useAsync();
  const docs = data?.results || [];
  const go = () => run(async () => setRes(await post("/documents/compare/", { doc_a: Number(a), doc_b: Number(b) })));
  const ST = { changed: ["O'zgargan", "warn"], added: ["Qo'shilgan", "ok"], removed: ["O'chirilgan", "danger"], same: ["O'zgarmagan", ""] };
  return (
    <div className="stack" style={{ "--gap": "20px" }}>
      <PageHead title={t("Ikki versiyani solishtirish")}>{t("Ikki versiyani solishtiring: nima o'zgardi va qayerda xavf oshdi.")}</PageHead>
      <Panel pad><div className="row top">
        <Field label={t("Eski versiya")}><select className="select" value={a} onChange={(e) => setA(e.target.value)}><option value="">—</option>{docs.map((x) => <option key={x.id} value={x.id}>{t(x.title)}</option>)}</select></Field>
        <Field label={t("Yangi versiya")}><select className="select" value={b} onChange={(e) => setB(e.target.value)}><option value="">—</option>{docs.map((x) => <option key={x.id} value={x.id}>{t(x.title)}</option>)}</select></Field>
        <div style={{ alignSelf: "flex-end" }}><Button variant="primary" icon={FileDiff} disabled={!a || !b || a === b} loading={busy} onClick={go}>{t("Solishtirish")}</Button></div>
      </div></Panel>
      {res && <>
        <div className="grid g4">
          <div className="panel metric"><div className="v">{res.summary.changed}</div><div className="l">{t("o'zgargan band")}</div></div>
          <div className="panel metric"><div className="v">{res.summary.added}</div><div className="l">{t("qo'shilgan")}</div></div>
          <div className="panel metric"><div className="v">{res.summary.removed}</div><div className="l">{t("o'chirilgan")}</div></div>
          <div className="panel metric"><div className="v" style={{ color: res.summary.risk_up ? "var(--danger)" : undefined }}>{res.summary.risk_up}</div><div className="l">{t("xavf oshgan")}</div></div>
        </div>
        <Panel>
          <div className="list">{res.changes.filter((c) => c.status !== "same").map((c) => (
            <div key={c.ref} style={{ padding: "14px 20px" }} className="stack">
              <div className="row"><b>{c.ref}-{t("band")}</b><Badge tone={ST[c.status]?.[1]}>{t(ST[c.status]?.[0] || c.status)}</Badge>
                {c.risk_added?.length > 0 && <Badge tone="danger">{t("Yangi xavf")}: {c.risk_added.map((value) => t(value)).join(", ")}</Badge>}</div>
              {c.diff?.length > 0 ? <p className="quote">{c.diff.map((x, i) => <span key={i}>{x.old && <span className="diff-del">{x.old}</span>} {x.new && <span className="diff-ins">{x.new}</span>} </span>)}</p>
                : <p className="quote">{c.status === "removed" ? <span className="diff-del">{c.old}</span> : <span className="diff-ins">{c.new}</span>}</p>}
            </div>
          ))}</div>
        </Panel>
      </>}
    </div>
  );
}

export function Templates() {
  const t = useT();
  const [sp] = useSearchParams();
  const area = sp.get("area") || "";
  const { user } = useAuth();
  const { data, loading } = useApi("/templates/");
  const gen = useApi(user ? "/documents/generated/" : null);
  const rows = (data || []).filter((x) => !area || x.area === area);
  return (
    <div className="stack" style={{ "--gap": "22px" }}>
      <PageHead title={t("Hujjat shablonlari")}>{t("Savollarga javob bering — hujjat tayyor bo'ladi.")}</PageHead>
      {loading && <Loading />}
      <div className="grid g3">
        {rows.map((x) => (
          <Link key={x.id} to={`/app/templates/${x.id}`} className="panel pad stack" style={{ "--gap": "8px", textDecoration: "none", color: "inherit" }}>
            <div className="row between"><Badge tone="blue">{t(AREAS[x.area] || x.area)}</Badge>{x.is_premium && <Badge tone="warn">{t("Pro")}</Badge>}</div>
            <h3 style={{ fontSize: "var(--fs-lg)" }}>{t(x.title)}</h3>
            <p className="small muted">{t(x.description)}</p>
            <span className="xs muted">{x.fields_count} {t("ta savol")} · {t("versiya")} {x.version} · {t("tasdiqlangan")} {d(x.approved_at)}</span>
          </Link>
        ))}
      </div>
      {(gen.data || []).length > 0 && (
        <Panel title={t("Tayyorlangan hujjatlarim")}>
          <div className="list">{gen.data.map((g) => (
            <div key={g.id} className="list-item"><FilePlus2 size={18} /><div className="grow">{t(g.title)} <span className="xs muted">· {d(g.created_at)}</span></div>
              {g.is_draft && <Badge tone="warn">{t("Qoralama")}</Badge>}
              <Button size="sm" icon={Download} onClick={() => download(`/documents/generated/${g.id}/export/?fmt=docx`, `${g.title}.docx`)}>DOCX</Button>
              <Button size="sm" icon={Download} onClick={() => download(`/documents/generated/${g.id}/export/?fmt=pdf`, `${g.title}.pdf`)}>PDF</Button>
            </div>
          ))}</div>
        </Panel>
      )}
    </div>
  );
}

export function TemplateForm() {
  const t = useT();
  const { id } = useParams();
  const { data: tpl, loading } = useApi(`/templates/${id}/`);
  const [ans, setAns] = useState({});
  const [check, setCheck] = useState(null);
  const [done, setDone] = useState(null);
  const [busy, run] = useAsync();
  const submit = (draft = false) => run(async () => {
    const r = await post("/documents/generate/", { template_version: tpl.version_id, answers: ans, continue_as_draft: draft }, { idem: idemKey() });
    if (r.ok === false) setCheck(r); else { setDone(r); setCheck(null); }
  });
  if (loading || !tpl) return <Loading rows={6} />;
  const missing = new Set((check?.missing_fields || []).map((m) => m.name));
  const conflictFields = new Set((check?.conflicts || []).flatMap((c) => c.fields));
  return (
    <div className="doc-view">
      <div className="stack" style={{ "--gap": "18px" }}>
        <PageHead title={t(tpl.title)}>{t(tpl.description)}</PageHead>
        <Panel pad>
          <form className="stack" onSubmit={(e) => { e.preventDefault(); submit(false); }}>
            {tpl.fields.map((f) => {
              const bad = missing.has(f.name) || conflictFields.has(f.name);
              const common = { id: f.name, className: `${f.type === "textarea" ? "textarea" : f.type === "select" ? "select" : "input"} ${bad ? "bad" : ""}`,
                value: ans[f.name] || "", onChange: (e) => setAns({ ...ans, [f.name]: e.target.value }), placeholder: t(f.placeholder || "") };
              return (
                <Field key={f.name} label={`${t(f.label)}${f.required ? " *" : ""}`} htmlFor={f.name} hint={t(f.help)} error={missing.has(f.name) ? t("To'ldirilmagan") : undefined}>
                  {f.type === "textarea" ? <textarea {...common} /> : f.type === "select"
                    ? <select {...common}><option value="">—</option>{f.options.map((o) => <option key={o.value} value={o.value}>{t(o.label)}</option>)}</select>
                    : <input {...common} type={f.type === "date" ? "date" : f.type === "number" ? "text" : "text"} inputMode={f.type === "number" || f.type === "phone" ? "numeric" : undefined} />}
                </Field>
              );
            })}
            {check && <Note tone="warn">
              <b>{t(check.detail)}</b>
              {check.missing_fields.length > 0 && <div>{t("Bo'sh")}: {check.missing_fields.map((m) => t(m.label)).join(", ")}</div>}
              {check.conflicts.map((c) => <div key={t(c.message)}>{t(c.message)}</div>)}
              <div className="row" style={{ marginTop: 8 }}><Button size="sm" onClick={() => submit(true)}>{t("QORALAMA sifatida davom etish")}</Button></div>
            </Note>}
            <Button variant="primary" size="lg" loading={busy}>{t("Hujjatni tayyorlash")}</Button>
          </form>
        </Panel>
      </div>
      <div className="stack" style={{ position: "sticky", top: 84 }}>
        {done ? (
          <Panel pad className="stack">
            <Note tone={done.is_draft ? "warn" : "ok"}>{done.is_draft ? t("Qoralama tayyor — bo'sh maydonlarni to'ldirib qayta yarating.") : t("Hujjat tayyor.")}</Note>
            <div className="row" style={{ marginTop: 12 }}>
              <Button variant="primary" icon={Download} onClick={() => download(`/documents/generated/${done.id}/export/?fmt=docx`, `${t(tpl.title)}.docx`)}>DOCX</Button>
              <Button icon={Download} onClick={() => download(`/documents/generated/${done.id}/export/?fmt=pdf`, `${t(tpl.title)}.pdf`)}>PDF</Button>
            </div>
            {done.body && <pre className="paper-text" style={{ border: "1px solid var(--rule)", borderRadius: 12, marginTop: 14, maxHeight: 420 }}>{done.body}</pre>}
          </Panel>
        ) : (
          <Panel pad className="stack">
            <div className="small" style={{ fontWeight: 600 }}>{t("Qayerga topshiriladi")}</div>
            <p className="small">{t(tpl.filing_place || "—")}</p>
            {tpl.attachments?.length > 0 && <><div className="small" style={{ fontWeight: 600, marginTop: 10 }}>{t("Ilovalar")}</div>
              <ul className="small" style={{ paddingLeft: 18, margin: "4px 0" }}>{tpl.attachments.map((a) => <li key={a}>{t(a)}</li>)}</ul></>}
            {tpl.law_refs?.length > 0 && <><div className="small" style={{ fontWeight: 600, marginTop: 10 }}>{t("Asos bo'lgan normalar")}</div>
              <div className="stack" style={{ "--gap": "4px" }}>{tpl.law_refs.map((r) => <span key={r.article_id} className="cite">{t(r.label)}</span>)}</div></>}
            {tpl.state_duty_url && <a className="small" href={tpl.state_duty_url} target="_blank" rel="noreferrer" style={{ marginTop: 10, display: "block" }}>{t("Davlat boji va elektron topshirish")}</a>}
          </Panel>
        )}
      </div>
    </div>
  );
}

export { money };
