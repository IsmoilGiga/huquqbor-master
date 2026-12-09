import { createContext, useCallback, useContext, useEffect, useState } from "react";
import { AlertTriangle, CheckCircle2, Info, X, Inbox } from "lucide-react";
import { useT } from "../lib/i18n";
import { initials } from "../lib/format";

export function Button({ variant = "", size = "", icon: Icon, children, loading, className = "", ...rest }) {
  return (
    <button className={`btn ${variant} ${size} ${className}`} disabled={loading || rest.disabled} {...rest}>
      {loading ? <span className="spin" aria-hidden /> : Icon ? <Icon aria-hidden /> : null}
      {children}
    </button>
  );
}

export function Field({ label, hint, error, children, htmlFor }) {
  return (
    <div className="field">
      {label && <label htmlFor={htmlFor}>{label}</label>}
      {children}
      {error ? <span className="err">{error}</span> : hint ? <span className="hint">{hint}</span> : null}
    </div>
  );
}

export function Badge({ tone = "", icon: Icon, children, title }) {
  return <span className={`badge ${tone}`} title={title}>{Icon && <Icon aria-hidden />}{children}</span>;
}

export function Urgency({ level }) {
  const t = useT();
  const labels = { U0: "Axborot", U1: "Muddat bor", U2: "72 soat ichida", U3: "Darhol" };
  if (!level) return null;
  return <span className={`badge urg ${level}`}>{level} · {t(labels[level] || "")}</span>;
}

export function Note({ tone = "", icon, children }) {
  const Icon = icon || (tone === "danger" || tone === "warn" ? AlertTriangle : tone === "ok" ? CheckCircle2 : Info);
  return <div className={`note ${tone}`}><Icon aria-hidden /><div>{children}</div></div>;
}

export function Panel({ title, action, children, pad, className = "", ...rest }) {
  return (
    <section className={`panel ${pad ? "pad" : ""} ${className}`} {...rest}>
      {title && <div className="panel-head"><h3>{title}</h3>{action}</div>}
      {children}
    </section>
  );
}

export function Empty({ icon: Icon = Inbox, title, children, action }) {
  return (
    <div className="empty">
      <Icon aria-hidden />
      {title && <h4>{title}</h4>}
      {children && <p className="small" style={{ maxWidth: 420 }}>{children}</p>}
      {action}
    </div>
  );
}

export function Loading({ rows = 3 }) {
  return (
    <div className="stack" style={{ "--gap": "10px", padding: 16 }} aria-busy="true">
      {Array.from({ length: rows }).map((_, i) => <div key={i} className="skel" style={{ height: 18, width: `${90 - i * 12}%` }} />)}
    </div>
  );
}

export function ErrorBox({ error, retry }) {
  const t = useT();
  if (!error) return null;
  return (
    <Note tone="danger">
      {t(error.message || "Ma'lumotni yuklab bo'lmadi.")}{" "}
      {retry && <button className="btn sm ghost" onClick={retry}>{t("Qayta urinish")}</button>}
    </Note>
  );
}

export function Avatar({ name, color = "#2F3FD8", size = 44 }) {
  return <span className="avatar" style={{ background: color, "--size": `${size}px` }} aria-hidden>{initials(name)}</span>;
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="tabs" role="tablist">
      {tabs.map(([k, label, count]) => (
        <button key={k} role="tab" aria-selected={value === k} className={`tab ${value === k ? "on" : ""}`} onClick={() => onChange(k)}>
          {label}{count ? <span className="muted"> · {count}</span> : null}
        </button>
      ))}
    </div>
  );
}

export function Seg({ options, value, onChange, label }) {
  return (
    <div className="seg" role="group" aria-label={label}>
      {options.map(([k, l]) => <button key={k} className={value === k ? "on" : ""} aria-pressed={value === k} onClick={() => onChange(k)}>{l}</button>)}
    </div>
  );
}

export function Modal({ open, onClose, title, children, wide }) {
  const t = useT();
  useEffect(() => {
    if (!open) return undefined;
    const esc = (e) => e.key === "Escape" && onClose?.();
    window.addEventListener("keydown", esc);
    return () => window.removeEventListener("keydown", esc);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="overlay" onMouseDown={(e) => e.target === e.currentTarget && onClose?.()}>
      <div className={`modal ${wide ? "wide" : ""}`} role="dialog" aria-modal="true" aria-label={title}>
        <div className="modal-head">
          <h3>{title}</h3>
          <button className="btn icon ghost" onClick={onClose} aria-label={t("Yopish")}><X /></button>
        </div>
        <div className="modal-body">{children}</div>
      </div>
    </div>
  );
}

const ToastCtx = createContext(() => {});
export function ToastProvider({ children }) {
  const [items, setItems] = useState([]);
  const push = useCallback((text, tone = "") => {
    const id = Math.random();
    setItems((l) => [...l, { id, text, tone }]);
    setTimeout(() => setItems((l) => l.filter((x) => x.id !== id)), 4200);
  }, []);
  return (
    <ToastCtx.Provider value={push}>
      {children}
      <div className="toasts" role="status" aria-live="polite">
        {items.map((x) => <div key={x.id} className={`toast ${x.tone}`}>{x.tone === "error" ? <AlertTriangle size={18} /> : <CheckCircle2 size={18} />}{x.text}</div>)}
      </div>
    </ToastCtx.Provider>
  );
}
export const useToast = () => useContext(ToastCtx);

export function PageHead({ title, children, action }) {
  return (
    <div className="page-head">
      <div><h1>{title}</h1>{children && <p>{children}</p>}</div>
      {action}
    </div>
  );
}

export function Metric({ value, label, tone }) {
  return <div className="panel metric"><div className="v" style={tone ? { color: `var(--${tone})` } : undefined}>{value}</div><div className="l">{label}</div></div>;
}

export function Meter({ value, max = 1, ok }) {
  const pct = Math.max(0, Math.min(100, (value / max) * 100));
  return <div className={`meter ${ok ? "ok" : ""}`} role="meter" aria-valuenow={Math.round(pct)} aria-valuemin={0} aria-valuemax={100}><i style={{ width: `${pct}%` }} /></div>;
}

export function Countdown({ until, onEnd }) {
  const [left, setLeft] = useState(() => Math.max(0, new Date(until) - Date.now()));
  useEffect(() => {
    const t = setInterval(() => {
      const l = Math.max(0, new Date(until) - Date.now());
      setLeft(l);
      if (l === 0) { clearInterval(t); onEnd?.(); }
    }, 1000);
    return () => clearInterval(t);
  }, [until, onEnd]);
  const m = Math.floor(left / 60000), s = Math.floor((left % 60000) / 1000);
  return <span className={`countdown ${left < 120000 ? "low" : ""}`} aria-live="off">{String(m).padStart(2, "0")}:{String(s).padStart(2, "0")}</span>;
}

export function useAsync() {
  const toast = useToast();
  const t = useT();
  const [busy, setBusy] = useState(false);
  const run = useCallback(async (fn, okText) => {
    setBusy(true);
    try {
      const r = await fn();
      if (okText) toast(okText);
      return r;
    } catch (e) {
      toast(t(e.message || "Xatolik yuz berdi"), "error");
      throw e;
    } finally { setBusy(false); }
  }, [toast, t]);
  return [busy, run];
}
