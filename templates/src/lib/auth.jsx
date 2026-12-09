import { createContext, useCallback, useContext, useEffect, useMemo, useState } from "react";
import { makeT } from "./i18n";
import { get, post, put, tokens } from "./api";

const AuthCtx = createContext(null);

export const ROLE_HOME = {
  client: "/app", partner: "/app", business: "/business", lawyer: "/lawyer", formation_admin: "/lawyer/formation",
  moderator: "/staff", legal_qa: "/qa", admin: "/staff",
};
export const ROLE_LABEL = {
  client: "Mijoz", business: "Biznes", lawyer: "Advokat", formation_admin: "Advokatlik tuzilmasi", moderator: "Moderator",
  legal_qa: "Legal QA", admin: "Administrator", partner: "Pro bono hamkor",
};

// Keep an explicit visitor choice when the account is loaded after signing in.
function loginPrefs(user, previous) {
  const pending = localStorage.getItem("hb_pending_locale");
  const fallback = { lang: user.language || previous.lang, script: user.script || previous.script };
  return { ...previous, ...(pending ? JSON.parse(pending) : fallback), largeFont: user.large_font };
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [ready, setReady] = useState(false);
  const [prefs, setPrefs] = useState(() => ({
    lang: localStorage.getItem("hb_lang") || "uz", script: localStorage.getItem("hb_script") || "latn",
    largeFont: localStorage.getItem("hb_large") === "1",
  }));

  const load = useCallback(async () => {
    if (!tokens.access && !tokens.refresh) { setReady(true); return; }
    try {
      const u = await get("/profile/");
      setUser(u);
      setPrefs((p) => loginPrefs(u, p));
    } catch { tokens.clear(); setUser(null); }
    setReady(true);
  }, []);

  useEffect(() => { load(); }, [load]);
  useEffect(() => {
    const out = () => { tokens.clear(); setUser(null); };
    window.addEventListener("hb:logout", out);
    return () => window.removeEventListener("hb:logout", out);
  }, []);
  useEffect(() => {
    localStorage.setItem("hb_lang", prefs.lang); localStorage.setItem("hb_script", prefs.script);
    localStorage.setItem("hb_large", prefs.largeFont ? "1" : "0");
    const t = makeT(prefs);
    document.title = t("HuquqBor — manbali huquqiy yordam");
    document.querySelector('meta[name="description"]')?.setAttribute("content", t("HuquqBor — huquqiy savolingizga manbasi ko'rsatilgan javob, tekshirilgan advokat va muddatlar nazorati."));
    document.documentElement.dataset.largeFont = prefs.largeFont ? "1" : "0";
    document.documentElement.lang = prefs.lang === "ru" ? "ru" : prefs.script === "cyrl" ? "uz-Cyrl" : "uz-Latn";
  }, [prefs]);

  useEffect(() => {
    const pending = localStorage.getItem("hb_pending_locale");
    if (!user?.id || !pending) return;
    let active = true;
    const choice = JSON.parse(pending);
    if (choice.lang !== prefs.lang || choice.script !== prefs.script) return;
    put("/profile/", { language: choice.lang, script: choice.script }).then(() => {
      if (active && localStorage.getItem("hb_pending_locale") === pending) localStorage.removeItem("hb_pending_locale");
    }).catch(() => {});
    return () => { active = false; };
  }, [user?.id, prefs.lang, prefs.script]);

  const signIn = useCallback((data) => {
    tokens.set(data.access, data.refresh);
    setUser(data.user);
    if (data.user) setPrefs((p) => loginPrefs(data.user, p));
  }, []);
  const signOut = useCallback(() => { tokens.clear(); setUser(null); }, []);
  const savePrefs = useCallback(async (patch) => {
    if (patch.lang) localStorage.setItem("hb_pending_locale", JSON.stringify({ lang: patch.lang, script: patch.script }));
    setPrefs((p) => ({ ...p, ...patch }));
    if (tokens.access) {
      const body = {};
      if (patch.largeFont === undefined) return;
      if (patch.largeFont !== undefined) body.large_font = patch.largeFont;
      try { setUser(await put("/profile/", body)); } catch { /* sozlama mahalliy saqlanadi */ }
    }
  }, []);

  const value = useMemo(() => ({ user, ready, prefs, signIn, signOut, savePrefs, reload: load, setUser }),
    [user, ready, prefs, signIn, signOut, savePrefs, load]);
  return <AuthCtx.Provider value={value}>{children}</AuthCtx.Provider>;
}

export const useAuth = () => useContext(AuthCtx);
export { post };
