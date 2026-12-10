import { useEffect, useRef, useState } from "react";
import { Link, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { Mic, MessageSquarePlus, SendHorizonal, Square } from "lucide-react";
import { AnswerCard, DemoNote, EmergencyPanel, normalizeMessage } from "../../components/Answer";
import { Badge, Button, Empty, Note, Urgency, useToast } from "../../components/ui";
import { ApiError, api, askStream, get } from "../../lib/api";
import { useApi } from "../../lib/hooks";
import { useT } from "../../lib/i18n";
import { AREAS, d } from "../../lib/format";

const STARTERS = [
  "Uy sotib olayotganimda meni aldashdi",
  "Meni kaltaklashdi. Nima qilay?",
  "Merosni qanday rasmiylashtiraman?",
  "Ish beruvchi 2 oydan beri oylik bermayapti",
  "Ijara tugadi, uy egasi depozitni qaytarmayapti",
  "Onlayn do'kondan olgan kiyimni qaytarsa bo'ladimi?",
  "Sud qaroriga qancha muddatda apellyatsiya berish mumkin?",
];

export default function Navigator() {
  const t = useT();
  const toast = useToast();
  const { id } = useParams();
  const go = useNavigate();
  const [sp, setSp] = useSearchParams();
  const list = useApi("/conversations/");
  const [items, setItems] = useState([]);
  const [convId, setConvId] = useState(id ? Number(id) : null);
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [rec, setRec] = useState(null);
  const endRef = useRef(null);
  const started = useRef(false);

  useEffect(() => {
    setConvId(id ? Number(id) : null);
    if (!id) { setItems([]); return; }
    get(`/conversations/${id}/`).then((c) => {
      setItems(c.messages.map((m) => (m.role === "user" ? { role: "user", text: m.text } : { role: "assistant", a: normalizeMessage(m) })));
    }).catch(() => setItems([]));
  }, [id]);

  useEffect(() => { endRef.current?.scrollIntoView({ behavior: "smooth", block: "end" }); }, [items]);

  const ask = async (q) => {
    const question = (q ?? text).trim();
    if (question.length < 3 || busy) return;
    setText(""); setBusy(true);
    setItems((l) => [...l, { role: "user", text: question }, { role: "assistant", streaming: "", tri: null }]);
    const patchLast = (fn) => setItems((l) => { const c = [...l]; c[c.length - 1] = fn(c[c.length - 1]); return c; });
    const immediate = /избил|избит|напали|побили|ударил|бьют|бь[её]т|угрожают|насили|калтак|kaltak|urishdi|zo[‘’']ravonlik|do[‘’']pposla|уришди/i.test(question);
    if (immediate) patchLast(x => ({ ...x, immediate: true }));
    try {
      await askStream({ question, conversation_id: convId || undefined }, (ev, data) => {
        if (ev === "triage") patchLast((x) => ({ ...x, tri: data }));
        if (ev === "token") patchLast((x) => ({ ...x, streaming: (x.streaming || "") + data.text }));
        if (ev === "done") {
          const a = { ...data, message_id: data.message?.id, claims: data.claims || [], confidence: data.confidence || data.confidence_level };
          patchLast(() => ({ role: "assistant", a }));
          if (!convId) { setConvId(data.conversation_id); go(`/app/navigator/${data.conversation_id}`, { replace: true }); }
          list.reload();
        }
      });
    } catch (e) {
      setItems((l) => l.slice(0, -1));
      toast(e instanceof ApiError && e.body?.code === "daily_limit" ? e.message : e.message || t("Javob olinmadi"), "error");
    } finally { setBusy(false); }
  };

  useEffect(() => {
    const q = sp.get("q");
    if (q && !started.current) { started.current = true; setSp({}, { replace: true }); ask(q); }
  }, []); // eslint-disable-line

  const toggleVoice = async () => {
    if (rec) { rec.stop(); return; }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mr = new MediaRecorder(stream);
      const chunks = [];
      mr.ondataavailable = (e) => chunks.push(e.data);
      mr.onstop = async () => {
        stream.getTracks().forEach((tr) => tr.stop()); setRec(null);
        const fd = new FormData(); fd.append("audio", new Blob(chunks, { type: "audio/webm" }), "voice.webm");
        try {
          const r = await api("/ai/voice/", { method: "POST", body: fd });
          if (r.text) { setText(r.text); toast(t("Matnni tekshirib, so'ng yuboring.")); } else toast(r.note || t("Ovoz tanilmadi"), "error");
        } catch (e) { toast(e.message, "error"); }
      };
      mr.start(); setRec(mr);
    } catch { toast(t("Mikrofonga ruxsat berilmadi"), "error"); }
  };

  return (
    <div className="nav-layout">
      <aside className="stack" style={{ position: "sticky", top: 84 }}>
        <Link to="/app/navigator" className="btn primary" onClick={() => { setItems([]); setConvId(null); }}><MessageSquarePlus />{t("Yangi savol")}</Link>
        <div className="panel">
          <div className="panel-head"><h3>{t("Suhbatlar")}</h3></div>
          <div className="list" style={{ maxHeight: "60vh", overflow: "auto" }}>
            {(list.data || []).length === 0 && <p className="small muted" style={{ padding: 16 }}>{t("Hali savol berilmagan.")}</p>}
            {(list.data || []).map((c) => (
              <Link key={c.id} to={`/app/navigator/${c.id}`} className="list-item" style={{ padding: "10px 14px", background: c.id === convId ? "var(--stamp-tint)" : undefined }}>
                <div className="grow">
                  <div className="small" style={{ fontWeight: 500, overflow: "hidden", textOverflow: "ellipsis", whiteSpace: "nowrap" }}>{c.title}</div>
                  <div className="xs muted">{t(AREAS[c.area] || c.area)} · {c.urgency} · {d(c.updated_at)}</div>
                </div>
              </Link>
            ))}
          </div>
        </div>
      </aside>

      <section className="stack" style={{ minHeight: "calc(100vh - 160px)" }}>
        {items.length === 0 && (
          <div className="stack" style={{ "--gap": "18px", paddingTop: 12 }}>
            <div><h1>{t("Vaziyatingizni yozing")}</h1>
              <p className="muted" style={{ marginTop: 6, maxWidth: "60ch" }}>{t("Ism, pasport yoki karta raqamini yozmang.")}</p></div>
            <div className="examples">{STARTERS.map((s) => <button key={s} className="chip" onClick={() => ask(t(s))}>{t(s)}</button>)}</div>
            <DemoNote />
          </div>
        )}
        <div className="thread">
          {items.map((it, i) => {
            if (it.role === "user") return <div key={i} className="bubble-user">{it.text}</div>;
            if (it.a) return (
              <div key={i} className="stack" style={{ "--gap": "12px" }}>
                {it.a.emergency && <EmergencyPanel data={it.a.emergency_screen} />}
                {(!it.a.emergency || it.a.general_guidance || it.a.claims?.length > 0) && <AnswerCard a={it.a} onAsk={(q) => setText(q)} />}
              </div>
            );
            return (
              <div key={i} className="answer" aria-busy="true">
                {it.immediate && <Note tone="danger"><strong>{t("O‘zbekistonda xavf tug‘ilsa, xavfsiz joyga o‘ting.")}</strong>
                  {" "}<a href="tel:102">{t("Ichki ishlar")} 102</a> · <a href="tel:103">{t("Tez yordam")} 103</a>
                </Note>}
                <div className="row" style={{ "--gap": "6px", marginBottom: 10 }}>
                  {it.tri ? <><Badge tone="blue">{t(AREAS[it.tri.area] || it.tri.area)}</Badge><Urgency level={it.tri.urgency} /></> : <span className="spin" />}
                  <span className="xs muted">{t("Manbalar qidirilmoqda va tekshirilmoqda…")}</span>
                </div>
                {it.tri?.urgency === "U3" ? <Note tone="danger">{t("Shoshilinch holat aniqlandi — yo'riqnoma ochilmoqda.")}</Note>
                  : <p className="text" style={{ whiteSpace: "pre-wrap" }}>{it.streaming}</p>}
              </div>
            );
          })}
          <div ref={endRef} />
        </div>
        <div className="grow" />
        <form className="composer" onSubmit={(e) => { e.preventDefault(); ask(); }}>
          <div className="box">
            <label htmlFor="q" className="sr-only">{t("Savol")}</label>
            <textarea id="q" rows={1} value={text} placeholder={items.length ? t("Aniqlashtiring yoki yangi savol bering…") : t("Masalan: meni ogohlantirmasdan ishdan bo'shatishdi")}
              onChange={(e) => { setText(e.target.value); e.target.style.height = "auto"; e.target.style.height = `${e.target.scrollHeight}px`; }}
              onKeyDown={(e) => { if (e.key === "Enter" && !e.shiftKey) { e.preventDefault(); ask(); } }} />
            <Button type="button" variant="ghost" className="icon" onClick={toggleVoice} aria-label={rec ? t("Yozishni to'xtatish") : t("Ovoz bilan")}>
              {rec ? <Square color="var(--danger)" /> : <Mic />}
            </Button>
            <Button variant="primary" className="icon" loading={busy} disabled={text.trim().length < 3} aria-label={t("Yuborish")}><SendHorizonal /></Button>
          </div>
          <p className="xs muted" style={{ marginTop: 6 }}>{t("AI tomonidan yaratilgan · tavsiyaviy. Advokat maslahati o'rnini bosmaydi.")} <span className="kbd">{t("Kirish tugmasi")}</span></p>
        </form>
      </section>
    </div>
  );
}
