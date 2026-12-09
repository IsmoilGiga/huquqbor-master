// API mijozi: JWT (access 15 daqiqa, refresh 30 kun), avtomatik yangilash, RFC 7807 xatolar.
import { CURRENT, makeT } from "./i18n";

function requestLocale() {
  return CURRENT.lang === "ru" ? "ru" : CURRENT.script === "cyrl" ? "uz-Cyrl" : "uz-Latn";
}

const BASE = "/api/v1";
const store = {
  get access() { return localStorage.getItem("hb_access"); },
  get refresh() { return localStorage.getItem("hb_refresh"); },
  set(access, refresh) {
    if (access) localStorage.setItem("hb_access", access);
    if (refresh) localStorage.setItem("hb_refresh", refresh);
  },
  clear() { localStorage.removeItem("hb_access"); localStorage.removeItem("hb_refresh"); },
};
export const tokens = store;

export class ApiError extends Error {
  constructor(status, body) {
    const message = body && (body.detail || body.title);
    super(makeT(CURRENT)(typeof message === "string" ? message : "So'rov bajarilmadi ({status})", { status }));
    this.status = status; this.body = body || {};
  }
}

let refreshing = null;
async function refreshToken() {
  if (!store.refresh) return false;
  refreshing = refreshing || fetch(`${BASE}/auth/token/refresh/`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ refresh: store.refresh }),
  }).then(async (r) => {
    if (!r.ok) { store.clear(); return false; }
    const d = await r.json(); store.set(d.access, d.refresh); return true;
  }).finally(() => { setTimeout(() => { refreshing = null; }, 0); });
  return refreshing;
}

export function idemKey() {
  return (crypto.randomUUID && crypto.randomUUID()) || `${Date.now()}-${Math.random().toString(16).slice(2)}`;
}

export async function api(path, { method = "GET", body, idem, raw, headers = {}, retry = true } = {}) {
  const h = { "Accept-Language": requestLocale(), ...headers };
  const isForm = body instanceof FormData;
  if (body !== undefined && !isForm) h["Content-Type"] = "application/json";
  if (store.access) h.Authorization = `Bearer ${store.access}`;
  if (idem) h["Idempotency-Key"] = idem === true ? idemKey() : idem;
  const res = await fetch(path.startsWith("/api") ? path : BASE + path, {
    method, headers: h, body: body === undefined ? undefined : isForm ? body : JSON.stringify(body),
  });
  if (res.status === 401 && retry && store.refresh) {
    if (await refreshToken()) return api(path, { method, body, idem, raw, headers, retry: false });
    window.dispatchEvent(new Event("hb:logout"));
  }
  if (raw) { if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => ({}))); return res; }
  if (res.status === 204) return null;
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new ApiError(res.status, data);
  return data;
}

export const get = (p) => api(p);
export const post = (p, body, opts = {}) => api(p, { method: "POST", body: body ?? {}, ...opts });
export const put = (p, body) => api(p, { method: "PUT", body });
export const patch = (p, body) => api(p, { method: "PATCH", body });
export const del = (p) => api(p, { method: "DELETE" });

// SSE (POST) — navigator javobini oqim bilan olish
export async function askStream(body, onEvent) {
  const h = { "Content-Type": "application/json", Accept: "text/event-stream", "Accept-Language": requestLocale() };
  if (store.access) h.Authorization = `Bearer ${store.access}`;
  let res = await fetch(`${BASE}/ai/legal-questions/`, { method: "POST", headers: h, body: JSON.stringify(body) });
  if (res.status === 401 && (await refreshToken())) {
    h.Authorization = `Bearer ${store.access}`;
    res = await fetch(`${BASE}/ai/legal-questions/`, { method: "POST", headers: h, body: JSON.stringify(body) });
  }
  if (!res.ok) throw new ApiError(res.status, await res.json().catch(() => ({})));
  const reader = res.body.getReader();
  const dec = new TextDecoder();
  let buf = "";
  for (;;) {
    const { value, done } = await reader.read();
    if (done) break;
    buf += dec.decode(value, { stream: true });
    let i;
    while ((i = buf.indexOf("\n\n")) >= 0) {
      const chunk = buf.slice(0, i); buf = buf.slice(i + 2);
      const ev = /event: (.+)/.exec(chunk)?.[1];
      const data = /data: ([\s\S]+)/.exec(chunk)?.[1];
      if (ev && data) onEvent(ev, JSON.parse(data));
    }
  }
}

export async function download(path, filename) {
  const res = await api(path, { raw: true });
  const blob = await res.blob();
  const url = URL.createObjectURL(blob);
  const a = Object.assign(document.createElement("a"), { href: url, download: filename });
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 2000);
}
