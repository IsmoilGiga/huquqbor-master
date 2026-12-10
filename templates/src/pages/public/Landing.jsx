import { EmergencyPanel } from "../../components/Answer";
import LawyerAvatar from "../../components/LawyerAvatar";
import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { ArrowUpRight, ShieldCheck } from "lucide-react";
import { Stamp, todayStamp } from "../../components/brand";
import { Badge, Button, Urgency } from "../../components/ui";
import { post } from "../../lib/api";
import { useApi, useDebounced } from "../../lib/hooks";
import { AREAS, money } from "../../lib/format";
import { useT } from "../../lib/i18n";
import { useAuth } from "../../lib/auth";

const EXAMPLES = [
  "Uy sotib olayotganimda meni aldashdi",
  "Uy egasi depozitni qaytarmayapti",
  "Aliment to'lanmayapti",
];

export default function Landing() {
  const t = useT();
  const go = useNavigate();
  const { user } = useAuth();
  const [q, setQ] = useState("");
  const [tri, setTri] = useState(null);
  const dq = useDebounced(q, 300);
  const lawyers = useApi("/providers/?available=");

  useEffect(() => {
    if (dq.trim().length < 8) { setTri(null); return; }
    let active = true;
    post("/navigator/triage/", { text: dq }).then(data => { if (active) setTri(data); }).catch(() => { if (active) setTri(null); });
    return () => { active = false; };
  }, [dq]);

  const submit = (e) => {
    e?.preventDefault();
    const next = `/app/navigator?q=${encodeURIComponent(q)}`;
    go(user ? next : `/login?next=${encodeURIComponent(next)}`);
  };

  return (
    <main style={{ overflowX: "clip" }}>
      <div className="wrap">
        <section className="hero">
          <div>
            <h1>{t("Huquqiy savolingizga qonun asosidagi javob")}</h1>
            <p className="lede">
              {t("Vaziyatni yozing — qonun moddasi bilan javob beramiz, kerak bo'lsa advokatga ulaymiz.")}
            </p>
            <form className="askbox" onSubmit={submit}>
              <label htmlFor="hero-q" className="sr-only">{t("Vaziyatingizni yozing")}</label>
              <textarea id="hero-q" value={q} onChange={(e) => setQ(e.target.value)} rows={3}
                placeholder={t("Vaziyatingizni oddiy so‘zlar bilan yozing…")}
                onKeyDown={(e) => { if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) submit(e); }} />
              <div className="bar">
                <div className="triage-live grow" aria-live="polite">
                  {tri ? (
                    <>
                      <Badge tone="blue">{t(AREAS[tri.area] || tri.area_label)}</Badge>
                      <Urgency level={tri.urgency} />
                      {tri.deadline_risk && <Badge tone="warn">{t("Muddat xavfi bor")}</Badge>}
                      {tri.state_aid_possible && <Badge tone="ok">{t("Bepul yordam mumkin")}</Badge>}
                    </>
                  ) : null}
                </div>
                {tri?.urgency === "U3"
                  ? <Button type="submit" variant="danger" size="lg">{t("Javob olish")}</Button>
                  : <Button type="submit" variant="primary" size="lg" disabled={q.trim().length < 3}>{t("Javob olish")}</Button>}
              </div>
            </form>
            {tri?.emergency_screen && <EmergencyPanel data={tri.emergency_screen} />}
            <div className="examples">
              {EXAMPLES.map((x) => <button key={x} className="chip" onClick={() => setQ(t(x))}>{t(x)}</button>)}
            </div>
          </div>

          <figure className="doc-sheet" style={{ margin: 0 }} aria-label={t("Javob namunasi")}>
            <div className="doc-q">{t("Ogohlantirmasdan ishdan bo'shatishdi. Nima qilay?")}</div>
            <div className="doc-meta">
              <Badge tone="blue">{t("Mehnat")}</Badge><Urgency level="U1" /><Badge tone="ok">{t("Manbalar tekshirildi")}</Badge>
            </div>
            <ul className="claims">
              <li><span className="n">1</span><div>
                <div className="quote">{t("«Xodim mehnat shartnomasi bekor qilinishi haqida oldindan yozma ravishda ogohlantiriladi.»")}</div>
                <span className="cite">{t("Mehnat kodeksi, 1-modda")} <ArrowUpRight size={13} /></span></div></li>
            </ul>
            <div className="answer-foot" style={{ marginTop: 18, paddingRight: 110 }}>
              <span className="xs" style={{ color: "var(--warn)", fontWeight: 600 }}>{t("Sudga murojaat muddati: 1 oy (taxminiy)")}</span>
              <span className="xs muted">{t("AI tomonidan yaratilgan · tavsiyaviy")}</span>
            </div>
            <Stamp className="hero-stamp stamp-in" size={150} top="MANBA TEKSHIRILDI" bottom="HUQUQBOR" center="✓" sub={todayStamp()} />
            <figcaption className="sr-only">{t("Namunaviy javob: har bir da'vo moddaga bog'langan")}</figcaption>
          </figure>
        </section>
      </div>

      <section className="section" style={{ background: "var(--surface)", borderTop: "1px solid var(--rule)", borderBottom: "1px solid var(--rule)" }}>
        <div className="wrap">
          <div className="section-head"><h2>{t("Qanday ishlaydi")}</h2></div>
          <div className="steps">
            {[
              ["Savol bering", "Oddiy so'z bilan yozing."],
              ["Javob oling", "Har bir fikr qonun moddasi bilan."],
              ["Advokatga ulaning", "Litsenziyasi tekshirilgan, narxi oldindan ma'lum."],
            ].map(([h, p], i) => (
              <div className="step" key={h}><div className="k">{i + 1}</div><h3>{t(h)}</h3><p>{t(p)}</p></div>
            ))}
          </div>
        </div>
      </section>

      <section className="section">
        <div className="wrap grid g2" style={{ "--gap": "28px", alignItems: "start" }}>
          <div className="band-sos">
            <div className="big">112</div>
            <div>
              <h3 style={{ fontSize: "var(--fs-xl)" }}>{t("Ushlab turishgan bo'lsa yoki xavf bo'lsa")}</h3>
              <p style={{ marginTop: 8 }}>{t("Advokat talab qiling. Tushunmagan hujjatni imzolamang.")}</p>
              <Link to="/emergency" className="btn lg" style={{ marginTop: 18, color: "var(--danger)" }}>{t("Shoshilinch yo'riqnoma")}</Link>
            </div>
          </div>
          <div className="panel">
            <div className="panel-head"><h3>{t("Tasdiqlangan advokatlar")}</h3><Link to="/lawyers" className="small">{t("Hammasi")}</Link></div>
            {(lawyers.data?.results || []).slice(0, 3).map((l) => (
              <Link key={l.id} to={`/lawyers/${l.id}`} className="list-item" style={{ borderTop: "1px solid var(--rule)" }}>
                <LawyerAvatar provider={l} size={54} />
                <div className="grow">
                  <div style={{ fontWeight: 600 }}>{t(l.name)} {l.is_demo && <span className="xs muted">· {t("Namuna profil")}</span>} <ShieldCheck size={15} style={{ display: "inline", color: "var(--ok)", verticalAlign: -2 }} /></div>
                  <div className="small muted">{t(l.headline)}</div>
                </div>
                <div className="small nowrap" style={{ textAlign: "right" }}>
                  <div style={{ fontWeight: 600 }}>★ {l.rating}</div><div className="muted">{t("{p}dan", { p: money(l.min_price) })}</div>
                </div>
              </Link>
            ))}
            {lawyers.loading && <div style={{ padding: 20 }}><div className="skel" style={{ height: 40 }} /></div>}
          </div>
        </div>
      </section>

    </main>
  );
}
