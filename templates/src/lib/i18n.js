// Interface copy is authored in Uzbek Latin, with Russian translations and Uzbek Cyrillic rendering.
import { createContext, useContext } from "react";
import { RU } from "./ru";
import { systemTextRu } from "./systemRu";

import { uzbekText } from "./uz";
export { latToCyr } from "./uz";

// Joriy til: React tashqarisidagi yordamchi funksiyalar (masalan, money) ham bilsin
export const CURRENT = { lang: "uz", script: "latn" };

export const I18nCtx = createContext({ lang: "uz", script: "latn" });

export function makeT({ lang, script }) {
  return (s, vars) => {
    if (["HuquqBor", "O‘zbekcha", "Ўзбекча", "Русский", "English"].includes(s)) return s;
    let out = s;
    if (lang === "ru") out = systemTextRu(s, RU);
    else if (lang === "uz") out = uzbekText(s, script);
    if (vars && typeof out === "string") for (const [k, v] of Object.entries(vars)) out = out.replace(`{${k}}`, v);
    return out;
  };
}

export function useT() {
  const ctx = useContext(I18nCtx);
  return makeT(ctx);
}
export function useLang() { return useContext(I18nCtx); }
