import { useT } from "../lib/i18n";
import { localeTag } from "../lib/format";
import { useId } from "react";

/* Logo: muhr (seal) ichida "H" va tasdiq belgisi. Wordmark — Literata. */
export function Mark({ size = 36, title = "HuquqBor" }) {
  const dots = Array.from({ length: 36 }, (_, i) => {
    const a = (2 * Math.PI * i) / 36;
    return <circle key={i} cx={32 + 26.9 * Math.cos(a)} cy={32 + 26.9 * Math.sin(a)} r="0.85" fill="#fff" fillOpacity=".55" />;
  });
  return (
    <svg width={size} height={size} viewBox="0 0 64 64" role="img" aria-label={title}>
      <circle cx="32" cy="32" r="30" fill="#2F3FD8" />
      <circle cx="32" cy="32" r="23.7" fill="#1F2BA6" />
      <circle cx="32" cy="32" r="23.7" fill="none" stroke="#fff" strokeOpacity=".9" strokeWidth="1.1" />
      {size >= 40 && dots}
      <rect x="21.2" y="19.5" width="5.6" height="25" rx="2.8" fill="#fff" />
      <rect x="37.2" y="19.5" width="5.6" height="25" rx="2.8" fill="#fff" />
      <path d="M23.6 33 L29.4 38.6 L45.6 21.6" fill="none" stroke="#F2B632" strokeWidth="4.6" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

export function Logo({ size = 34, dark = false }) {
  return (
    <span style={{ display: "inline-flex", alignItems: "center", gap: 10 }}>
      <Mark size={size} />
      <span className="logo-word" style={{ font: `700 ${Math.round(size * 0.68)}px/1 var(--serif)`, letterSpacing: "-0.02em", color: dark ? "#fff" : "var(--ink)" }}>
        HuquqBor
      </span>
    </span>
  );
}

/* Muhr: "tekshirildi" belgisi. Matn halqa bo'ylab yoziladi, siyoh doni (feTurbulence) bilan. */
export function Stamp({ top = "MANBA TEKSHIRILDI", bottom = "HUQUQBOR", center = "✓", sub = "", size = 120, color = "#2F3FD8",
  className = "", style }) {
  const id = useId().replace(/:/g, "");
  const t = useT();
  top = t(top); bottom = t(bottom);
  return (
    <svg className={className} style={style} width={size} height={size} viewBox="0 0 120 120" aria-hidden>
      <defs>
        <filter id={`ink${id}`} x="-5%" y="-5%" width="110%" height="110%">
          <feTurbulence type="fractalNoise" baseFrequency="1.3" numOctaves="2" seed="7" result="n" />
          <feColorMatrix in="n" type="matrix" values="0 0 0 0 0  0 0 0 0 0  0 0 0 0 0  0 0 0 -0.85 1.18" result="m" />
          <feComposite in="SourceGraphic" in2="m" operator="in" />
        </filter>
        <path id={`t${id}`} d="M 60 60 m -43 0 a 43 43 0 1 1 86 0" />
        <path id={`b${id}`} d="M 60 60 m -43 0 a 43 43 0 0 0 86 0" />
      </defs>
      <g filter={`url(#ink${id})`} fill={color} stroke={color}>
        <circle cx="60" cy="60" r="56" fill="none" strokeWidth="3.2" />
        <circle cx="60" cy="60" r="50" fill="none" strokeWidth="1.2" />
        <circle cx="60" cy="60" r="31" fill="none" strokeWidth="1.2" />
        <text fontFamily="Golos Text, sans-serif" fontWeight="700" fontSize="10.5" letterSpacing="1.6" stroke="none">
          <textPath href={`#t${id}`} startOffset="50%" textAnchor="middle">{top}</textPath>
        </text>
        <text fontFamily="Golos Text, sans-serif" fontWeight="600" fontSize="9.5" letterSpacing="2" stroke="none">
          <textPath href={`#b${id}`} startOffset="50%" textAnchor="middle" dominantBaseline="hanging">{bottom}</textPath>
        </text>
        <text x="60" y={sub ? 62 : 70} textAnchor="middle" fontFamily="Literata, serif" fontWeight="700" fontSize={sub ? 22 : 30} stroke="none">{center}</text>
        {sub && <text x="60" y="77" textAnchor="middle" fontFamily="Golos Text, sans-serif" fontWeight="600" fontSize="9" stroke="none">{sub}</text>}
        <circle cx="17" cy="60" r="2" stroke="none" /><circle cx="103" cy="60" r="2" stroke="none" />
      </g>
    </svg>
  );
}

export function todayStamp() {
  return new Intl.DateTimeFormat(localeTag(), { timeZone: "Asia/Tashkent", day: "2-digit", month: "2-digit", year: "numeric" }).format(new Date());
}
