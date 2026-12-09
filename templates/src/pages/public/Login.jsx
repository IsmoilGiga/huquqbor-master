import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import { KeyRound, Smartphone } from "lucide-react";
import LanguagePicker from "../../components/LanguagePicker";
import { Logo, Stamp } from "../../components/brand";
import { Button, Field, Note } from "../../components/ui";
import { get, post } from "../../lib/api";
import { useAuth, ROLE_LABEL } from "../../lib/auth";
import { useT } from "../../lib/i18n";
import { homeFor } from "../../components/Shell";

export default function Login() {
  const t = useT();
  const go = useNavigate();
  const [sp] = useSearchParams();
  const { signIn, user } = useAuth();
  const [step, setStep] = useState("phone");
  const [phone, setPhone] = useState("+998 ");
  const [code, setCode] = useState("");
  const [dev, setDev] = useState("");
  const [mfa, setMfa] = useState(null);
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const [demo, setDemo] = useState([]);
  const next = sp.get("next");

  useEffect(() => { get("/auth/demo-accounts/").then(setDemo).catch(() => {}); }, []);
  useEffect(() => { if (user && step === "phone") go(next || homeFor(user), { replace: true }); }, [user]); // eslint-disable-line

  const finish = (data) => {
    if (data.mfa_required) { setMfa(data); setCode(data.dev_totp || ""); setStep("mfa"); return; }
    signIn(data);
    go(next || homeFor(data.user), { replace: true });
  };
  const run = async (fn) => {
    setBusy(true); setErr("");
    try { await fn(); } catch (e) { setErr(e.message); } finally { setBusy(false); }
  };
  const request = (p = phone) => run(async () => {
    const r = await post("/auth/otp/request/", { phone: p });
    setDev(r.dev_code || ""); setCode(r.dev_code || ""); setStep("code");
  });
  const verify = () => run(async () => finish(await post("/auth/otp/verify/", { phone, code })));
  const verifyMfa = () => run(async () => finish(await post("/auth/2fa/verify/", { mfa_token: mfa.mfa_token, code })));
  const oneId = () => run(async () => { const r = await get("/auth/oneid/start/"); window.location.href = r.url; });

  return (
    <div className="auth">
      <div className="art">
        <Link to="/" style={{ color: "#fff" }}><span style={{ display: "inline-flex", padding: 6, background: "#fff", borderRadius: 14 }}><Logo size={30} /></span></Link>
        <div>
          <h2>{t("Har bir javob — manba bilan. Har bir advokat — tekshirilgan.")}</h2>
          <p style={{ marginTop: 14, opacity: .85, maxWidth: 460 }}>{t("Telefon raqamingiz bilan kiring.")}</p>
        </div>
        <p className="small" style={{ opacity: .7 }}>{t("Shoshilinch holatda — 112")}</p>
        <Stamp className="big-stamp" size={380} color="#ffffff" top="HUQUQBOR · MANBALI JAVOB" bottom="TEKSHIRILDI" center="✓" />
      </div>
      <div className="form">
        <div className="stack" style={{ "--gap": "20px" }}>
          <div className="row between"><div className="mobile-only"><Logo size={30} /></div><div className="grow" /><LanguagePicker /></div>
          {step === "phone" && (<>
            <div><h2>{t("Kirish")}</h2><p className="muted" style={{ marginTop: 6 }}>{t("SMS orqali bir martalik kod yuboramiz.")}</p></div>
            <form className="stack" onSubmit={(e) => { e.preventDefault(); request(); }}>
              <Field label={t("Telefon raqami")} htmlFor="phone">
                <input id="phone" className="input" inputMode="tel" autoComplete="tel" value={phone} onChange={(e) => setPhone(e.target.value)} />
              </Field>
              {err && <Note tone="danger">{err}</Note>}
              <Button variant="primary" size="lg" loading={busy} icon={Smartphone}>{t("Kodni yuboring")}</Button>
            </form>
            <div className="row" style={{ "--gap": "8px" }}>
              <hr className="divider grow" /><span className="xs muted">{t("yoki")}</span><hr className="divider grow" />
            </div>
            <Button size="lg" onClick={oneId} icon={KeyRound}>{t("OneID orqali kirish")}</Button>
            {demo.length > 0 && (
              <div className="stack" style={{ "--gap": "8px" }}>
                <div className="small" style={{ fontWeight: 600 }}>{t("Demo akkauntlar")}</div>
                <div className="demo-acc">
                  {demo.map((a) => (
                    <button key={a.phone} onClick={() => { setPhone(a.phone); request(a.phone); }}>
                      <b>{t(a.full_name)}</b>{t(ROLE_LABEL[a.role] || a.role_label)}
                    </button>
                  ))}
                </div>
                <p className="xs muted">{t("Demo rejimida SMS va 2FA kodi avtomatik to'ldiriladi.")}</p>
              </div>
            )}
          </>)}
          {step === "code" && (
            <form className="stack" onSubmit={(e) => { e.preventDefault(); verify(); }}>
              <div><h2>{t("Kodni kiriting")}</h2><p className="muted" style={{ marginTop: 6 }}>{phone} {t("raqamiga 6 xonali kod yuborildi.")}</p></div>
              <input className="input otp" inputMode="numeric" autoComplete="one-time-code" maxLength={6} value={code}
                onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} aria-label={t("SMS kod")} autoFocus />
              {dev && <Note>{t("Demo kod")}: <b>{dev}</b></Note>}
              {err && <Note tone="danger">{err}</Note>}
              <Button variant="primary" size="lg" loading={busy} disabled={code.length !== 6}>{t("Kirish")}</Button>
              <button type="button" className="btn ghost" onClick={() => { setStep("phone"); setCode(""); }}>{t("Raqamni o'zgartirish")}</button>
            </form>
          )}
          {step === "mfa" && (
            <form className="stack" onSubmit={(e) => { e.preventDefault(); verifyMfa(); }}>
              <div><h2>{t("Ikki bosqichli tekshiruv")}</h2>
                <p className="muted" style={{ marginTop: 6 }}>{t("Authenticator ilovasidagi 6 xonali kodni kiriting.")}</p></div>
              <input className="input otp" inputMode="numeric" maxLength={6} value={code} onChange={(e) => setCode(e.target.value.replace(/\D/g, ""))} autoFocus aria-label={t("2FA")} />
              {mfa?.dev_totp && <Note>{t("Demo 2FA kodi")}: <b>{mfa.dev_totp}</b></Note>}
              {err && <Note tone="danger">{err}</Note>}
              <Button variant="primary" size="lg" loading={busy} disabled={code.length !== 6}>{t("Tasdiqlash")}</Button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
