import { useEffect, useId, useRef, useState } from "react";
import { Check, ChevronDown, Globe2 } from "lucide-react";
import { useAuth } from "../lib/auth";
import { useT } from "../lib/i18n";

const choices = [
  { lang: "uz", script: "latn", tag: "uz-Latn", name: "O‘zbekcha", label: "O‘zbekcha · Lotin" },
  { lang: "uz", script: "cyrl", tag: "uz-Cyrl", name: "Ўзбекча", label: "Ўзбекча · Кирилл" },
  { lang: "ru", script: "cyrl", tag: "ru", name: "Русский", label: "Русский" },
];

export default function LanguagePicker() {
  const { prefs, savePrefs } = useAuth();
  const t = useT();
  const id = useId();
  const root = useRef(null);
  const trigger = useRef(null);
  const options = useRef([]);
  const [open, setOpen] = useState(false);
  const selected = choices.findIndex(c => c.lang === prefs.lang && c.script === prefs.script);
  const current = choices[selected] || choices[0];

  useEffect(() => {
    if (!open) return;
    options.current[Math.max(selected, 0)]?.focus();
    const outside = e => { if (!root.current?.contains(e.target)) setOpen(false); };
    document.addEventListener("pointerdown", outside);
    return () => document.removeEventListener("pointerdown", outside);
  }, [open, selected]);

  function close() {
    setOpen(false);
    trigger.current.focus();
  }
  function move(e, index) {
    const count = choices.length;
    const next = { ArrowDown: (index + 1) % count, ArrowUp: (index + count - 1) % count, Home: 0, End: count - 1 }[e.key];
    if (next !== undefined) { e.preventDefault(); options.current[next].focus(); }
    if (e.key === "Escape") { e.preventDefault(); close(); }
  }

  return <div ref={root} className="language-picker" onBlur={e => {
    if (e.relatedTarget && !e.currentTarget.contains(e.relatedTarget)) setOpen(false);
  }}>
    <button type="button" className="language-trigger" ref={trigger} aria-haspopup="menu"
      aria-expanded={open} aria-controls={open ? id : undefined} aria-label={`${t("Til")}: ${current.label}`}
      onClick={() => setOpen(v => !v)} onKeyDown={e => {
        if (["ArrowDown", "ArrowUp"].includes(e.key)) { e.preventDefault(); setOpen(true); }
      }}>
      <Globe2 aria-hidden size={18} /><span lang={current.tag}>{current.name}</span><ChevronDown aria-hidden size={15} />
    </button>
    {open && <div className="language-options" role="menu" aria-label={t("Til")} id={id}>
      {choices.map((choice, i) => <button key={choice.tag} type="button" role="menuitemradio"
        aria-checked={choice === current} tabIndex={-1} ref={el => { options.current[i] = el; }}
        onKeyDown={e => move(e, i)} onClick={() => {
          savePrefs({ lang: choice.lang, script: choice.script }); close();
        }}>
        <span lang={choice.tag}>{choice.label}</span>{choice === current && <Check size={17} aria-hidden />}
      </button>)}
    </div>}
  </div>;
}
