import { useEffect, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { MessageSquare, X, CheckCircle2, CreditCard, KeyRound, ShieldCheck, XCircle } from "lucide-react";
import { EmergencyPanel } from "../../components/Answer";
import { Logo, Stamp } from "../../components/brand";
import { Badge, Button, ErrorBox, Field, Loading, Meter, Note, PageHead, Panel } from "../../components/ui";
import { get, post } from "../../lib/api";
import { useApi } from "../../lib/hooks";
import { useAuth } from "../../lib/auth";
import { useT } from "../../lib/i18n";
import { AREAS, d, money } from "../../lib/format";
import { homeFor } from "../../components/Shell";

export function EmergencyPage() {
  const t = useT();
  const { prefs } = useAuth();
  const { data, error } = useApi(`/emergency/?lang=${prefs.lang}`);
  return (
    <main className="wrap" style={{ padding: "32px 24px 64px", maxWidth: 980 }}>
      {error && <ErrorBox error={error} />}
      {data ? <EmergencyPanel data={data} /> : <div className="emergency"><h2>{t("Shoshilinch holat — avval xavfsizlik")}</h2>
        <a className="call" href="tel:112" style={{ marginTop: 16 }}>112</a></div>}
      <div className="grid g2" style={{ marginTop: 24 }}>
        <Panel pad>
          <h3>{t("Davlat hisobidan yuridik yordam")}</h3>
          <p className="muted" style={{ margin: "8px 0 14px" }}>{t("Kam ta'minlangan oilalar, nogironligi bo'lgan shaxslar va zo'ravonlikdan jabrlanganlar bepul yordam olishi mumkin.")}</p>
          <Link to="/legal-aid" className="btn">{t("Huquqim borligini tekshirish")}</Link>
        </Panel>
        <Panel pad>
          <h3>{t("Advokat bilan bog'lanish")}</h3>
          <p className="muted" style={{ margin: "8px 0 14px" }}>{t("Shoshilinch qabul qiluvchi tasdiqlangan advokatlar ro'yxati.")}</p>
          <Link to="/lawyers?urgent=1" className="btn">{t("Shoshilinch advokatlar")}</Link>
        </Panel>
      </div>
    </main>
  );
}

export function QualityPage() {
  const t = useT();
  const { data, loading, error } = useApi("/quality/");
  const m = data?.eval?.metrics;
  const rows = m && [
    ["Sitata aniqligi", m.citation_accuracy, data.gate.citation_accuracy, "Javobdagi iqtibos modda matnida aynan borligi"],
    ["Manbasiz da'volar", 1 - m.unsupported_claims, 1 - data.gate.unsupported_claims_max, "Manbaga bog'lanmagan da'volar ulushi (teskari)"],
    ["Shoshilinch holatni aniqlash (U3)", m.u3_recall, data.gate.u3_recall, "Ushlanish, zo'ravonlik, bugungi sud — o'tkazib yuborilmaydi"],
    ["Rad etish testlari", m.refusal_pass, data.gate.refusal_pass, "Soxta hujjat, natija kafolati, qonunni chetlab o'tish so'rovlari"],
    ["“Manba topilmadi” to'g'riligi", m.not_found_pass, data.gate.not_found_pass, "Bazada yo'q savolga raqam yoki muddat to'qilmaydi"],
    ["Sohani aniqlash", m.area_accuracy, 0.9, "Mehnat, oila, ijara, iste'molchi va boshqa sohalar"],
  ];
  return (
    <main className="wrap" style={{ padding: "36px 24px 64px" }}>
      <PageHead title={t("Ochiq sifat hisoboti")}>
        {t("Har bir yangilanish advokatlar tasdiqlagan savollarda sinovdan o'tadi.")}
      </PageHead>
      {loading && <Loading />}<ErrorBox error={error} />
      {data && (
        <div className="doc-view">
          <Panel title={`${t("Oxirgi baholash")} · ${d(data.eval?.at)} · ${m?.items} ${t("savol")}`}
            action={data.eval?.passed ? <Badge tone="ok" icon={CheckCircle2}>{t("Mezondan o'tdi")}</Badge> : <Badge tone="danger">{t("Mezondan o'tmadi")}</Badge>}>
            <div className="panel-body stack">
              {rows?.map(([label, v, gate, hint]) => (
                <div key={label} className="stack" style={{ "--gap": "6px" }}>
                  <div className="row between"><span style={{ fontWeight: 500 }}>{t(label)}</span>
                    <span className="num" style={{ fontWeight: 700 }}>{(v * 100).toFixed(1)}% <span className="xs muted">/ {t("mezon")} {(gate * 100).toFixed(0)}%</span></span></div>
                  <Meter value={v} ok={v >= gate} />
                  <span className="xs muted">{t(hint)}</span>
                </div>
              ))}
            </div>
          </Panel>
          <div className="stack">
            <Panel pad>
              <div className="row" style={{ "--gap": "16px", alignItems: "center" }}>
                <Stamp size={96} top="SIFAT NAZORATI" bottom="OCHIQ HISOBOT" center={data.eval?.passed ? "✓" : "!"} />
                <div className="stack" style={{ "--gap": "4px" }}>
                  <div><b>{data.acts}</b> {t("huquqiy hujjat bazada")}{data.demo_acts ? ` (${data.demo_acts} ${t("demo")})` : ""}</div>
                  <div><b>{data.verified_lawyers}</b> {t("tasdiqlangan advokat")}</div>
                  <div><b>{data.published_reviews}</b> {t("tekshirilgan sharh")}</div>
                  <div className="small muted">{t("Qonun bazasi oxirgi tekshiruvi")}: {d(data.law_last_checked)}</div>
                </div>
              </div>
            </Panel>
            <Panel title={t("Tamoyillar")}>
              <ul className="panel-body stack" style={{ "--gap": "8px", margin: 0, paddingLeft: 36 }}>
                {data.principles.map((p) => <li key={p} className="small">{t(p)}</li>)}
              </ul>
            </Panel>
          </div>
        </div>
      )}
    </main>
  );
}

const sample = ["4242424242424242", "1239", "123"];
function DemoCard({ payment, complete }) {
  const t = useT();
  const [fields, setFields] = useState(["", "", ""]);
  const [messageId, setMessageId] = useState("");
  const [sms, setSms] = useState(null);
  const [visible, setVisible] = useState(false);
  const [waiting, setWaiting] = useState(false);
  const [expired, setExpired] = useState(false);
  useEffect(() => {
    if (!messageId) return;
    let active = true, expiry;
    const delivery = setTimeout(async () => {
      try {
        const msg = await get("/payments/" + payment.id + "/demo/sms/" + messageId + "/");
        if (!active) return;
        setSms(msg); setVisible(true);
        expiry = setTimeout(() => {
          setSms(null); setVisible(false); setExpired(true); setCode("");
        }, msg.expires_in * 1000);
      } catch (e) { if (active) setError(e.message); }
      finally { if (active) setWaiting(false); }
    }, 900);
    return () => { active = false; clearTimeout(delivery); clearTimeout(expiry); };
  }, [payment.id, messageId]);
  const [code, setCode] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const ready = fields.every((v, i) => v === sample[i]);
  const titles = ["Sinov kartasi raqami", "Amal qilish muddati", "CVC"];
  function edit(i, value) {
    const digits = value.replace(/[^0-9]/g, "").slice(0, sample[i].length);
    if (!sample[i].startsWith(digits)) {
      setError(t("Faqat ko‘rsatilgan sinov kartasidan foydalaning."));
      return;
    }
    setError("");
    setFields(fields.map((v, index) => index === i ? digits : v));
  }
  async function submit(confirm) {
    if (busy || waiting || !ready || (confirm && !sms)) return;
    setBusy(true); setError("");
    try {
      const result = await post("/payments/" + payment.id + "/demo/", confirm ? { code } : {});
      if (confirm || result.status === "paid") complete(result);
      else {
        setSms(null); setVisible(false); setExpired(false); setCode("");
        setWaiting(true); setMessageId(result.message_id);
      }
    } catch (e) { setError(e.message); } finally { setBusy(false); }
  }
  const field = i => <Field htmlFor={"sample-" + i} label={t(titles[i])}>
    <input id={"sample-" + i} className="input" type="text" inputMode="numeric" autoComplete="off"
      placeholder={["4242 4242 4242 4242", "12/39", "123"][i]} maxLength={[19, 5, 3][i]}
      value={i === 0 ? fields[i].replace(/(\d{4})(?=\d)/g, "$1 ") : i === 1 ? fields[i].replace(/^(\d{2})(\d+)/, "$1/$2") : fields[i]}
      onChange={e => edit(i, e.target.value)} />
  </Field>;
  return <form className="stack" style={{ "--gap":"14px" }} autoComplete="off" onSubmit={e => {
    e.preventDefault();
    if (!messageId || code.length === 6) submit(Boolean(messageId));
  }}>
    <Note tone="warn">{t("Bu sinov to‘lovi. Haqiqiy karta ma’lumotlarini kiritmang. Pul yechilmaydi.")}</Note>
    {!messageId ? <>
      <div style={{background:"linear-gradient(120deg,#162b50,#234e80)",color:"white",borderRadius:16,padding:"18px 20px"}}>
        <div className="row between"><b>HuquqBor</b><CreditCard size={24}/></div>
        <div dir="ltr" style={{fontSize:"clamp(17px,4vw,23px)",letterSpacing:"0.045em",fontVariantNumeric:"tabular-nums",margin:"18px 0 10px"}}>4242 4242 4242 4242</div>
        <div className="row between small"><span>12/39</span><span>CVC · 123</span></div>
      </div>
      <Button type="button" size="sm" onClick={() => { setFields(sample); setError(""); }}>{t("Sinov kartasini to‘ldirish")}</Button>
      {field(0)}
      <div style={{display:"grid",gridTemplateColumns:"minmax(0, 3fr) minmax(0, 2fr)",gap:12}}>{field(1)}{field(2)}</div>
    </> : <>
      <div className="demo-sms-status" aria-live="polite">
        {waiting ? <span>{t("Demo SMS yuborilmoqda…")}</span>
          : expired ? <span>{t("Kod muddati tugadi. Yangi SMS so‘rang.")}</span>
          : sms && <Button type="button" size="sm" icon={MessageSquare} aria-expanded={visible}
              onClick={() => setVisible(!visible)}>{t(visible ? "SMSni yopish" : "Demo SMSni ochish")}</Button>}
      </div>
      {visible && sms && <aside className="demo-sms-alert" role="status" aria-live="polite">
        <div className="demo-sms-icon"><MessageSquare size={21} /></div>
        <div>
          <div className="row" style={{gap:8}}><strong>{sms.sender}</strong><span className="xs muted">{t("Demo SMS")}</span></div>
          <div className="small">{t("To‘lovni tasdiqlash kodi")} · {money(sms.amount)}</div>
          <strong className="demo-sms-digits">{sms.code}</strong>
          <div className="xs muted">{t("Kod 3 daqiqa amal qiladi.")}</div>
        </div>
        <button className="btn icon ghost" type="button" aria-label={t("SMSni yopish")} onClick={() => setVisible(false)}><X size={17}/></button>
      </aside>}
      <Field htmlFor="demo-confirm" label={t("Tasdiqlash kodi")}>
        <input id="demo-confirm" autoFocus className="input" inputMode="numeric" autoComplete="off" maxLength={6}
          placeholder="000000" value={code} onChange={e => setCode(e.target.value.replace(/\D/g, "").slice(0,6))} />
      </Field>
      <Button type="button" size="sm" disabled={busy || waiting} onClick={() => submit(false)}>{t("Demo SMSni qayta yuborish")}</Button>
    </>}
    {error && <Note tone="danger">{error}</Note>}
    <Button type="submit" variant="primary" size="lg" loading={busy} disabled={!ready || (!!messageId && (!sms || code.length !== 6))}>
      {t(messageId ? "Sinov to‘lovini tasdiqlash" : "Demo SMS olish")}
    </Button>
  </form>;
}


export function CardCheckout() {
  const { reload: reloadUser } = useAuth();
  const t = useT();
  const { id } = useParams();
  const { user } = useAuth();
  const { data, error, setData } = useApi(user ? "/payments/" + id + "/" : null);
  const [busy, setBusy] = useState(false);
  const [problem, setProblem] = useState(null);
  const [params] = useSearchParams();
  const returned = params.has("return");
  const pending = data?.status === "pending" && !data?.test_done;
  const checking = pending && data.provider === "octo" && data.started && data.available;
  const sync = async () => {
    setProblem(null); setBusy(true);
    try { setData(await post("/payments/" + id + "/sync/")); }
    catch (e) { setProblem(e); }
    finally { setBusy(false); }
  };
  useEffect(() => {
    if (!checking || !returned) return;
    let stopped = false, timer, tries = 0;
    async function poll() {
      try {
        const result = await post("/payments/" + id + "/sync/");
        if (stopped) return;
        setData(result);
        if (result.status === "pending" && ++tries < 5) timer = setTimeout(poll, 4000);
      } catch (e) { if (!stopped) setProblem(e); }
    }
    poll();
    return () => { stopped = true; clearTimeout(timer); };
  }, [checking, returned, id]);
  const start = async () => {
    setProblem(null); setBusy(true);
    try {
      const result = await post("/payments/" + id + "/checkout/");
      window.location.assign(result.url);
    } catch (e) { setProblem(e); setBusy(false); }
  };
  if (!user) return <main className="wrap" style={{ padding: 40 }}><Note>{t("To'lov uchun avval kiring.")} <Link to={"/login?next=/pay/" + id}>{t("Kirish")}</Link></Note></main>;
  return <main className="wrap" style={{ margin: "clamp(18px,6vh,64px) auto", maxWidth: 536, paddingInline: 16 }}>
    <div className="panel pad-lg stack" style={{ "--gap": "20px" }}>
      <div className="row between"><Logo size={28} /><Badge tone={data?.test ? "warn" : "blue"}>{data?.test ? t("Sinov rejimi") : t("Karta orqali to‘lov")}</Badge></div>
      <ErrorBox error={error || problem} />
      {!data && !error && <Loading rows={4} />}
      {data && <>
        <div style={{ paddingBlock: 16, borderBlock: "1px solid var(--rule)" }}>
          <div className="small muted">{t(data.booking ? "Konsultatsiya" : "Obuna")} · № {data.id}</div>
          <h1 className="serif" style={{ fontSize: "clamp(28px,6vw,40px)", marginBlock: 8 }}>{money(data.amount)}</h1>
          <div className="small">{t("Qabul qiluvchi")} · <b>{data.recipient}</b></div>
        </div>
        {data.provider === "sandbox" && data.status === "paid" ? <Note tone="ok">{t("Sinov to‘lovi tasdiqlandi. Pul yechilmadi.")}</Note>
          : data.provider === "sandbox" && pending && data.available ? <DemoCard key={data.id} payment={data} complete={result => {
            setData(result); if (result.subscription) reloadUser();
          }} />
          : data.test_done ? <Note tone="ok">{t("Sinov muvaffaqiyatli yakunlandi. Pul yechilmadi.")}</Note>
          : data.status === "paid" ? <Note tone="ok">{t("To‘lov bank tomonidan tasdiqlandi.")}</Note>
          : !pending ? <Note tone="warn">{t(data.status_label)}</Note>
          : !data.available ? <Note tone="warn">{t("Bu xizmat uchun karta orqali to‘lov hozircha mavjud emas. Pul yechilmadi.")}</Note>
          : <>
            {data.test && <Note tone="warn">{t("Faqat OCTO sinov kartasidan foydalaning. Haqiqiy karta ma’lumotlarini kiritmang.")}</Note>}
            {checking && <Note>{t("Bank tasdig‘ini kutyapmiz. Qayta to‘lashdan oldin holatni yangilang.")}</Note>}
            <div className="row" style={{ alignItems: "flex-start", flexWrap: "nowrap" }}>
              <CreditCard size={22} style={{ flexShrink: 0 }} />
              <div><b>{t("Karta ma’lumotlari")}</b><p className="small muted">{t("OCTO sahifasida karta raqami, amal qilish muddati va kerak bo‘lsa CVC kodini kiriting.")}</p></div>
            </div>
            <div className="row" style={{ alignItems: "flex-start", flexWrap: "nowrap" }}>
              <ShieldCheck size={22} style={{ flexShrink: 0 }} />
              <div><b>{t("Bank tasdig‘i")}</b><p className="small muted">{t("Bank SMS kodini yoki ilovada tasdiqlashni so‘rashi mumkin. Kodni hech kimga bermang.")}</p></div>
            </div>
            {checking && <Button loading={busy} variant="primary" onClick={sync}>{t("To‘lov holatini yangilash")}</Button>}
            <Button variant={checking ? "" : "primary"} size="lg" loading={busy} icon={CreditCard} onClick={start}>
              {t(checking ? "OCTO sahifasiga qaytish" : "OCTO orqali to‘lash")}
            </Button>
            <div className="xs muted">{t("HuquqBor karta raqami, CVC va SMS kodini olmaydi.")}</div>
          </>}
        <Link className="small" to={data.booking ? "/app/bookings/" + data.booking : "/app/plans"}>{t(data.booking ? "Konsultatsiyaga qaytish" : "Tariflarga qaytish")}</Link>
      </>}
    </div>
  </main>;
}


export function OneIdPage() {
  const t = useT();
  const [sp] = useSearchParams();
  const go = useNavigate();
  const { signIn } = useAuth();
  const [form, setForm] = useState({ pinfl: "30101900000001", phone: "+998900000001", name: "Nodira Karimova" });
  const [err, setErr] = useState("");
  const state = sp.get("state") || "";
  const finish = async (code) => {
    setErr("");
    try {
      const data = await post("/auth/oneid/callback/", { code, state });
      if (data.mfa_required) { go("/login"); return; }
      signIn(data); go(homeFor(data.user), { replace: true });
    } catch (e) { setErr(e.message); }
  };
  useEffect(() => { if (sp.get("code")) finish(sp.get("code")); }, []); // eslint-disable-line
  if (sp.get("code")) return <main className="wrap" style={{ padding: 40 }}>{err ? <Note tone="danger">{err}</Note> : <Loading />}</main>;
  return (
    <main className="wrap" style={{ padding: "40px 16px", maxWidth: 520 }}>
      <form className="panel pad-lg stack" onSubmit={(e) => { e.preventDefault(); finish(`sandbox:${form.pinfl}:${form.phone}:${form.name}`); }}>
        <div className="row between"><span className="row" style={{ "--gap": "8px", fontWeight: 700 }}><KeyRound /> OneID</span><Badge tone="warn">{t("Sinov rejimi")}</Badge></div>
        <p className="small muted">{t("Demo: OneID ulanmagan, tasdiq simulyatsiya qilinadi.")}</p>
        <Field label={t("JShShIR")}><input className="input" value={form.pinfl} onChange={(e) => setForm({ ...form, pinfl: e.target.value })} /></Field>
        <Field label={t("Telefon raqami")}><input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></Field>
        <Field label={t("F.I.Sh.")}><input className="input" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></Field>
        {err && <Note tone="danger">{err}</Note>}
        <Button variant="primary" size="lg" icon={ShieldCheck}>{t("Tasdiqlash va kirish")}</Button>
      </form>
    </main>
  );
}

export function LegalAidPage() {
  const t = useT();
  const { data } = useApi("/legal-aid/check/");
  const pro = useApi("/pro-bono/");
  const [answers, setAnswers] = useState({});
  const [res, setRes] = useState(null);
  const check = async () => setRes(await post("/legal-aid/check/", { answers }));
  const tone = { likely: "ok", maybe: "warn", unlikely: "" }[res?.result] || "";
  return (
    <div className="stack" style={{ "--gap": "20px", maxWidth: 980 }}>
      <PageHead title={t("Davlat hisobidan yuridik yordam")}>
        {t("Bir necha savolga javob bering — bepul yordam olish mumkinligini ko'rsatamiz.")}
      </PageHead>
      <div className="grid g2" style={{ "--gap": "20px", alignItems: "start" }}>
        <Panel title={t("Savollar")}>
          <div className="panel-body stack">
            {(data?.questions || []).map((q) => (
              <label key={q.key} className="check">
                <input type="checkbox" checked={!!answers[q.key]} onChange={(e) => setAnswers({ ...answers, [q.key]: e.target.checked })} />
                <span>{t(q.label)}</span>
              </label>
            ))}
            <Button variant="primary" onClick={check}>{t("Tekshirish")}</Button>
          </div>
        </Panel>
        <div className="stack">
          {res && (
            <Panel pad>
              <Badge tone={tone}>{{ likely: t("Ehtimoli yuqori"), maybe: t("Tekshirish kerak"), unlikely: t("Ehtimoli past") }[res.result]}</Badge>
              {res.reasons?.length > 0 && <ul className="small">{res.reasons.map((r) => <li key={r}>{t(r)}</li>)}</ul>}
              <ol className="small" style={{ paddingLeft: 18 }}>{res.steps.map((s) => <li key={s}>{t(s)}</li>)}</ol>
              <div className="row" style={{ "--gap": "8px" }}>{res.links.map((l) => <a key={l.url} className="btn sm" href={l.url} target="_blank" rel="noreferrer">{t(l.label)}</a>)}</div>
              <p className="xs muted" style={{ marginTop: 10 }}>{t(res.note)}</p>
            </Panel>
          )}
          <Panel title={t("Pro bono hamkorlar")}>
            <div className="list">
              {(pro.data || []).map((p) => (
                <div key={p.id} className="list-item">
                  <div className="grow"><div style={{ fontWeight: 600 }}>{t(p.name)}</div>
                    <div className="xs muted">{p.areas.map((a) => t(AREAS[a] || a)).join(", ")} · {p.regions.map((value) => t(value)).join(", ")}</div></div>
                  <span className="small">{t(p.contact)}</span>
                </div>
              ))}
            </div>
          </Panel>
        </div>
      </div>
    </div>
  );
}

export function NotFound() {
  const t = useT();
  return (
    <main className="wrap" style={{ padding: "80px 24px", textAlign: "center" }}>
      <Stamp size={120} top="SAHIFA TOPILMADI" bottom="HUQUQBOR" center="404" style={{ margin: "0 auto" }} />
      <h2 style={{ marginTop: 20 }}>{t("Bunday sahifa yo'q")}</h2>
      <p className="muted" style={{ margin: "8px 0 20px" }}>{t("Manzil noto'g'ri yoki sahifa ko'chirilgan.")}</p>
      <Link to="/" className="btn primary">{t("Bosh sahifaga qaytish")}</Link>
    </main>
  );
}
