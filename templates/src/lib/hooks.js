import { useCallback, useEffect, useRef, useState } from "react";
import { get } from "./api";
import { useLang } from "./i18n";

export function useApi(path, deps = []) {
  const [state, set] = useState({ data: null, loading: !!path, error: null });
  const requestId = useRef(0);
  const { lang, script } = useLang();
  const load = useCallback(async () => {
    const id = ++requestId.current;
    if (!path) return;
    set((s) => ({ ...s, loading: true, error: null }));
    try {
      const data = await get(path);
      if (id === requestId.current) set({ data, loading: false, error: null });
    } catch (error) {
      if (id === requestId.current) set({ data: null, loading: false, error });
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [path, lang, script, ...deps]);
  useEffect(() => { load(); return () => { ++requestId.current; }; }, [load]);
  return { ...state, reload: load, setData: (data) => set((s) => ({ ...s, data })) };
}

export function useDebounced(value, ms = 350) {
  const [v, setV] = useState(value);
  useEffect(() => { const t = setTimeout(() => setV(value), ms); return () => clearTimeout(t); }, [value, ms]);
  return v;
}

export function useNow(interval = 1000) {
  const [now, setNow] = useState(Date.now());
  useEffect(() => { const t = setInterval(() => setNow(Date.now()), interval); return () => clearInterval(t); }, [interval]);
  return now;
}
