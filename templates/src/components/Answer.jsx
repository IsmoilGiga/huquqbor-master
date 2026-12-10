import { useState } from "react";
import { Link } from "react-router-dom";
import { ArrowUpRight, BadgeCheck, CalendarClock, CircleHelp, FilePen, FileSearch, Flag, LifeBuoy, Phone, Scale, ThumbsUp } from "lucide-react";
import { Badge, Button, Modal, Note, Urgency, useToast } from "./ui";
import { Stamp, todayStamp } from "./brand";
import { post } from "../lib/api";
import { AREAS, CONFIDENCE, d } from "../lib/format";
import { uzbekExplanation } from "../lib/uz";
import { useLang, useT } from "../lib/i18n";

export function normalizeMessage(m) {
  const p = m.payload || {};
  return { ...p, text: m.text, message_id: m.id, confidence: m.confidence_level || p.confidence, claims: p.claims || [],
    checked_at: m.checked_at || p.checked_at, approved: m.approved };
}

const STEP_LINKS = {
  deadline: (s) => ({ to: "/app/calendar?calc=1", icon: CalendarClock }),
  document: () => ({ to: "/app/documents", icon: FileSearch }),
  template: (s, tri) => ({ to: `/app/templates?area=${tri?.area || ""}`, icon: FilePen }),
  lawyer: (s, tri) => ({ to: `/app/lawyers?area=${s.area || tri?.area || ""}${s.urgent ? "&urgent=1" : ""}`, icon: Scale }),
  legal_aid: () => ({ to: "/app/legal-aid", icon: LifeBuoy }),
  emergency: () => ({ to: "/emergency", icon: Phone }),
};

function renderLine(line, claims) {
  // "[1]" belgilarini manba havolasiga aylantiramiz
  const parts = line.split(/(\[\d+\])/g);
  return parts.map((p, i) => {
    const m = /^\[(\d+)\]$/.exec(p);
    if (!m) return <span key={i}>{p}</span>;
    const c = claims[Number(m[1]) - 1];
    return c ? <a key={i} href={`#src-${c.article_id}`} className="cite" style={{ verticalAlign: "super", fontSize: 11 }}>[{m[1]}]</a> : <span key={i}>{p}</span>;
  });
}

export function AnswerCard({ a, onAsk }) {
  const t = useT();
  const toast = useToast();
  const [fb, setFb] = useState(null);
  const [errOpen, setErrOpen] = useState(false);
  const [comment, setComment] = useState("");
  const tri = a.triage || {};
  const conf = CONFIDENCE[a.confidence] || CONFIDENCE.not_found;
  const { lang, script } = useLang();
  const answer = lang === "uz" && (a.lang || tri.lang) === "uz" ? uzbekExplanation(a.text, script) : a.text;
  const lines = (answer || "").split("\n").filter((l) => l.trim() !== "");
  const stamped = a.confidence === "verified" && a.claims?.length > 0;

  const feedback = async (kind, text = "") => {
    if (!a.message_id) return;
    await post(`/ai/answers/${a.message_id}/feedback/`, { kind, comment: text }).catch(() => {});
    setFb(kind);
    toast(kind === "error" ? t("Rahmat. Xabar legal QA navbatiga tushdi.") : t("Rahmat!"));
  };

  return (
    <article className="answer" aria-label={t("HuquqBor javobi")}>
      {stamped && (
        <Stamp className="stamp-corner" size={92} top="MANBA TEKSHIRILDI" bottom={a.demo_sources ? "DEMO BAZA" : "LEX.UZ"}
          center="✓" sub={todayStamp()} />
      )}
      <div className="row" style={{ "--gap": "6px", marginBottom: 12, paddingRight: stamped ? 84 : 0 }}>
        {tri.area && <Badge tone="blue">{t(AREAS[tri.area] || tri.area_label || "")}</Badge>}
        {tri.urgency && <Urgency level={tri.urgency} />}
        {a.general_guidance && <Badge tone="blue">{t("Umumiy huquqiy yo‘l-yo‘riq")}</Badge>}
        {(!a.general_guidance || a.claims?.length > 0) && <Badge tone={conf.cls}>{t(conf.label)}</Badge>}
        {a.refused && <Badge tone="danger">{t("Rad etildi")}</Badge>}
        {a.approved && <Badge tone="ok" icon={BadgeCheck}>{t("Advokat tasdiqlagan")}</Badge>}
      </div>

      <div className="stack" style={{ "--gap": "10px" }}>
        {lines.map((line, i) => {
          const m = /^(\d+)\.\s(.*)$/.exec(line);
          if (m) {
            const [title, ...rest] = m[2].split(": «");
            return (
              <ul key={i} className="claims"><li>
                <span className="n">{m[1]}</span>
                <div>
                  {rest.length ? <><div style={{ fontWeight: 600, fontSize: 14 }}>{title}</div>
                    <div className="quote">«{renderLine(rest.join(": «"), a.claims)}</div></> : <div>{renderLine(m[2], a.claims)}</div>}
                </div>
              </li></ul>
            );
          }
          return <p key={i} style={{ color: i === 0 ? "var(--ink-2)" : undefined }}>{renderLine(line, a.claims)}</p>;
        })}
      </div>

      {a.service_notice && <Note tone="warn">{t(a.service_notice)}</Note>}
      {a.versions?.length > 0 && (
        <div className="versions">
          {a.versions.slice(0, 1).map((v) => (
            [<div key="e" className="version">
              <div className="xs muted">{t("Voqea sanasidagi tahrir")} · {d(v.event_version.valid_from)} — {v.event_version.valid_to ? d(v.event_version.valid_to) : t("hozir")}</div>
              <div className="quote" style={{ marginTop: 6 }}>{v.event_version.text}</div>
            </div>,
            <div key="c" className="version now">
              <div className="xs muted">{t("Bugungi tahrir")} · {t("{sana}dan", { sana: d(v.current_version.valid_from) })}</div>
              <div className="quote" style={{ marginTop: 6 }}>{v.current_version.text}</div>
            </div>]
          ))}
        </div>
      )}

      {a.claims?.length > 0 && (
        <div style={{ marginTop: 16 }}>
          <div className="small" style={{ fontWeight: 600, marginBottom: 6 }}>{t("Manbalar")}</div>
          <ol className="stack" style={{ "--gap": "6px", margin: 0, paddingLeft: 18 }}>
            {a.claims.map((c) => (
              <li key={c.article_id} id={`src-${c.article_id}`} className="small">
                <a href={c.url} target="_blank" rel="noreferrer" className="row" style={{ display: "inline-flex", "--gap": "4px" }}>
                  {t(c.label)}<ArrowUpRight size={14} />
                </a>
                <span className="muted"> · {t("tahrir")} {d(c.valid_from)}{c.verified ? ` · ${t("iqtibos tekshirildi")}` : ""}</span>
                {c.is_demo && <span className="badge warn" style={{ marginLeft: 6, height: 20 }}>{t("demo matn")}</span>}
              </li>
            ))}
          </ol>
        </div>
      )}

      {a.questions?.length > 0 && (
        <div style={{ marginTop: 14 }}>
          <div className="small" style={{ fontWeight: 600, marginBottom: 8 }}><CircleHelp size={15} style={{ display: "inline", verticalAlign: -2 }} /> {t("Aniqlashtiruvchi savollar")}</div>
          <div className="examples" style={{ marginTop: 0 }}>
            {a.questions.map((q) => <button key={q} className="chip" onClick={() => onAsk?.(t(q))}>{t(q)}</button>)}
          </div>
        </div>
      )}

      {a.next_steps?.length > 0 && (
        <div className="row" style={{ "--gap": "8px", marginTop: 16 }}>
          {a.next_steps.map((s, i) => {
            const L = STEP_LINKS[s.kind]?.(s, tri);
            if (!L) return null;
            const Icon = L.icon;
            return <Link key={i} to={L.to} className={`btn sm ${s.kind === "emergency" ? "danger" : ""}`}><Icon />{t(s.label)}</Link>;
          })}
        </div>
      )}

      <div className="answer-foot">
        <span className="xs muted">{t(a.disclaimer || "AI tomonidan yaratilgan · tavsiyaviy")} · {t("Tekshirilgan sana")}: {d(a.checked_at)}</span>
        <div className="grow" />
        {a.message_id && (fb ? <span className="xs muted">{t("Fikringiz qabul qilindi")}</span> : <>
          <Button size="sm" variant="ghost" icon={ThumbsUp} onClick={() => feedback("helpful")}>{t("Foydali")}</Button>
          <Button size="sm" variant="ghost" icon={Flag} onClick={() => setErrOpen(true)}>{t("Xato bor")}</Button>
        </>)}
      </div>
      <Modal open={errOpen} onClose={() => setErrOpen(false)} title={t("Javobdagi xato haqida xabar")}>
        <div className="stack">
          <p className="small muted">{t("Xabaringiz legal QA (advokat) navbatiga tushadi. Shaxsiy ma'lumot yozmang.")}</p>
          <textarea className="textarea" value={comment} onChange={(e) => setComment(e.target.value)} placeholder={t("Nima noto'g'ri?")} />
          <div className="row" style={{ justifyContent: "flex-end" }}>
            <Button onClick={() => setErrOpen(false)}>{t("Bekor qilish")}</Button>
            <Button variant="primary" onClick={() => { feedback("error", comment); setErrOpen(false); }}>{t("Yuborish")}</Button>
          </div>
        </div>
      </Modal>
    </article>
  );
}

export function EmergencyPanel({ data }) {
  const t = useT();
  if (!data) return null;
  return (
    <section className="emergency" role="alert">
      <div className="row between top">
        <div className="stack" style={{ "--gap": "10px", maxWidth: 560 }}>
          <h2>{t(data.title)}</h2>
          {data.incident !== "assault" && <p style={{ opacity: .9 }}>{t("Hayot yoki sog'liqqa xavf bo'lsa, avval qo'ng'iroq qiling. Keyin quyidagilarni yodda tuting.")}</p>}
        </div>
        <div className="row">
          <a className="call" href={"tel:" + data.call}><Phone size={24} />{data.medical ? t("Ichki ishlar") + " " : ""}{data.call}</a>
          {data.medical && <a className="call" href={"tel:" + data.medical}><Phone size={24} />{t("Tez yordam")} {data.medical}</a>}
        </div>
      </div>
      <ul>{data.rights.map((r) => <li key={r}>{t(r)}</li>)}</ul>
      {data.legal_aid && <p style={{ opacity: .92 }}>{t(data.legal_aid)} <Link to="/legal-aid" style={{ color: "#fff" }}>{t("Tekshirish")}</Link></p>}
      {data.duty_lawyers?.length > 0 && (
        <div className="grid g3" style={{ marginTop: 14, "--gap": "10px" }}>
          {data.duty_lawyers.map((l) => (
            <a key={l.id} className="duty" href={`tel:${l.phone_public}`} style={{ color: "#fff", textDecoration: "none" }}>
              <div style={{ fontWeight: 600 }}>{l.user__full_name}</div>
              <div className="small" style={{ opacity: .85 }}>{t("Shoshilinch qabul qiluvchi advokat")}</div>
              <div style={{ fontWeight: 700, marginTop: 4 }}>{l.phone_public}</div>
            </a>
          ))}
        </div>
      )}
      <p className="small" style={{ marginTop: 14, opacity: .85 }}>{t(data.note)}</p>
    </section>
  );
}

export function DemoNote() {
  const t = useT();
  return <Note tone="warn">{t("Demo: matnlar namunaviy. Rasmiy matnni Lex.uz da tekshiring.")}</Note>;
}
