import LawyerAvatar from "../../components/LawyerAvatar";
import { useEffect, useId, useLayoutEffect, useMemo, useRef, useState } from "react";
import { Footer } from "../../components/Shell";
import "./Lawyers.css";
import { Link, useLocation, useNavigate, useParams, useSearchParams } from "react-router-dom";
import { BadgeCheck, Clock, Info, MapPin, ShieldCheck, SlidersHorizontal, Star, Video } from "lucide-react";
import { Stamp } from "../../components/brand";
import { Badge, Button, Countdown, Empty, ErrorBox, Field, Loading, Modal, Note, PageHead, Panel } from "../../components/ui";
import { ApiError, idemKey, post } from "../../lib/api";
import { useApi, useDebounced } from "../../lib/hooks";
import { useAuth } from "../../lib/auth";
import { useT } from "../../lib/i18n";
import { AREAS, LANGS, MODES, WEEKDAYS, d, hm, money, tashkentDayKey } from "../../lib/format";

const AREA_OPTS = ["labor", "family", "housing", "consumer", "business", "criminal", "procedure", "legal_aid"];

function LawyerRow({ l, base }) {
  const t = useT();
  const profile = base + "/" + l.id;
  return (
    <article className="directory-card panel">
      <div className="directory-identity">
        <LawyerAvatar provider={l} size={76} />
        <div className="directory-name">
          <h3><Link to={profile}>{t(l.name)}</Link></h3>
          <div className="directory-rating small">
            <span><Star size={15} aria-hidden />{l.rating || "—"}</span>
            <span>{t("Sharhlar")} · {l.reviews_count ?? 0}</span>
            <span>{t("Tajriba (yil)")} · {l.experience_years}</span>
          </div>
        </div>
      </div>
      <div className="directory-details">
        <div className="directory-badges">
          <Badge tone="ok" icon={BadgeCheck}>{t("Tasdiqlangan")}</Badge>
          {l.is_demo && <Badge>{t("Namuna profil")}</Badge>}
          {l.is_ad && <span className="ad-tag">{t("Reklama")}</span>}
          {l.accepts_urgent && <Badge tone="danger">{t("Shoshilinch qabul")}</Badge>}
        </div>
        <p className="small muted">{[l.provider_type_label, l.formation].filter(Boolean).map(value => t(value)).join(" · ")}</p>
        {l.headline && <p>{t(l.headline)}</p>}
        {l.reasons?.length > 0 && <ul className="directory-reasons" aria-label={t("Nega tavsiya qilindi")}>
          {l.reasons.map(r => <li key={r}>{t(r)}</li>)}
        </ul>}
      </div>
      <div className="directory-booking">
        <div className="directory-terms">
          <strong>{l.min_price == null ? "—" : t("{p}dan", { p: money(l.min_price) })}</strong>
          <div className="directory-time small">
            <Clock size={16} aria-hidden />
            {l.next_slot ? <div>{t("Eng yaqin bo'sh vaqt")}<time dateTime={l.next_slot}>{d(l.next_slot)} · {hm(l.next_slot)}</time></div> : t("Bo'sh vaqt yo'q")}
          </div>
        </div>
        <Link to={profile} className="btn primary">{t("Vaqt tanlash")}</Link>
      </div>
    </article>
  );
}

function DirectoryFields({ f, set, cp, setCp }) {
  const t = useT();
  const id = useId();
  return (
    <div className="directory-fields">
      <Field htmlFor={id + "-area"} label={t("Soha")}>
        <select id={id + "-area"} className="select" value={f.area || ""} onChange={(e) => set("area", e.target.value)}>
          <option value="">{t("Hammasi")}</option>
          {AREA_OPTS.map((a) => <option key={a} value={a}>{t(AREAS[a])}</option>)}
        </select>
      </Field>
      <Field htmlFor={id + "-lang"} label={t("Til")}>
        <select id={id + "-lang"} className="select" value={f.lang || ""} onChange={(e) => set("lang", e.target.value)}>
          <option value="">{t("Hammasi")}</option>{Object.entries(LANGS).map(([k, v]) => <option key={k} value={k}>{t(v)}</option>)}
        </select>
      </Field>
      <Field htmlFor={id + "-region"} label={t("Hudud")}>
        <select id={id + "-region"} className="select" value={f.region || ""} onChange={(e) => set("region", e.target.value)}>
          <option value="">{t("Hammasi")}</option>{["Toshkent", "Toshkent viloyati", "Samarqand"].map((r) => <option key={r} value={r}>{t(r)}</option>)}
        </select>
      </Field>
      <Field htmlFor={id + "-price"} label={t("Narx (so'mgacha)")}>
        <input id={id + "-price"} className="input" inputMode="numeric" value={f.price_max || ""} onChange={(e) => set("price_max", e.target.value.replace(/\D/g, ""))} placeholder="300000" />
      </Field>
      <label className="check"><input type="checkbox" checked={f.available === "1"} onChange={(e) => set("available", e.target.checked ? "1" : "")} />{t("48 soat ichida bo'sh vaqti bor")}</label>
      <label className="check"><input type="checkbox" checked={f.urgent === "1"} onChange={(e) => set("urgent", e.target.checked ? "1" : "")} />{t("Shoshilinch qabul qiladi")}</label>
      <Field htmlFor={id + "-other"} label={t("Qarshi taraf (ixtiyoriy)")} hint={t("Bu taraf bilan bog'liq advokatlar ro'yxatdan chiqariladi.")}>
        <input id={id + "-other"} className="input" value={cp} onChange={(e) => setCp(e.target.value)} placeholder={t("Masalan: Ofis Servis MChJ")} />
      </Field>
    </div>
  );
}

export function LawyersCatalog() {
  const t = useT();
  const [sp, setSp] = useSearchParams();
  const loc = useLocation();
  const isPublic = !loc.pathname.startsWith("/app");
  const base = isPublic ? "/lawyers" : "/app/lawyers";
  const [cp, setCp] = useState(sp.get("counterparty") || "");
  const dcp = useDebounced(cp, 500);
  const f = Object.fromEntries(sp.entries());
  const qs = new URLSearchParams({ ...f, counterparty: cp ? dcp : "" }).toString();
  const { data, loading, error } = useApi("/providers/?" + qs);
  const set = (k, v) => {
    const n = new URLSearchParams(sp);
    if (v) n.set(k, v); else n.delete(k);
    setSp(n, { replace: true });
  };
  const guide = data?.price_guide;
  const results = useRef(null);
  const layout = useRef(null);
  const filters = useRef(null);
  const [compact, setCompact] = useState(false);
  const [showFilters, setShowFilters] = useState(false);
  const active = [f.area, f.lang, f.region, f.price_max, f.available, f.urgent, cp].filter(Boolean).length;
  const reset = () => {
    setCp("");
    setSp({}, { replace: true });
  };
  useLayoutEffect(() => {
    // Measure the actual translated controls, including the large-text setting.
    const area = layout.current, sidebar = filters.current;
    const fit = () => {
      const small = area.clientWidth < sidebar.offsetWidth + 420 || area.clientHeight < sidebar.offsetHeight;
      setCompact(small);
      if (!small) setShowFilters(false);
    };
    const observer = new ResizeObserver(fit);
    observer.observe(area);
    observer.observe(sidebar);
    fit();
    return () => observer.disconnect();
  }, []);
  useEffect(() => { results.current.scrollTop = 0; }, [qs]);

  const fields = <DirectoryFields f={f} set={set} cp={cp} setCp={setCp} />;
  const clear = <Button variant="ghost" size="sm" disabled={!active} onClick={reset}>{t("Filtrlarni tozalash")}</Button>;
  return (
    <div className={isPublic ? "directory-page wrap" : "directory-page"}>
      <PageHead title={t("Tasdiqlangan advokatlar")} action={compact &&
        <Button icon={SlidersHorizontal} aria-haspopup="dialog" onClick={() => setShowFilters(true)}>
          {t("Filtrlar")}{active > 0 && <span className="directory-count">{active}</span>}
        </Button>}>
        {t("Faqat litsenziyasi tekshirilgan advokatlar.")}
      </PageHead>
      <div ref={layout} className="directory-layout" data-compact={compact || undefined}>
        <aside ref={filters} className="directory-filters" aria-label={t("Filtrlar")}>
          <Panel title={<span className="directory-filter-title"><SlidersHorizontal size={17} aria-hidden />{t("Filtrlar")}</span>} action={clear}>
            {fields}
          </Panel>
        </aside>
        <div className="directory-results" ref={results} role="region" aria-label={t("Tasdiqlangan advokatlar")} tabIndex={0} aria-busy={loading}>
          <ErrorBox error={error} />
          {loading && !data && <Panel><Loading rows={4} /></Panel>}
          {data?.ads?.map(l => <LawyerRow key={"ad" + l.id} l={l} base={base} />)}
          {data && !data.results.length && !loading && (
            <Panel><Empty title={t("Mos advokat topilmadi")} action={active ? clear : null}>
              {t("Filtrlarni kengaytiring yoki boshqa sohani tanlang.")}
            </Empty></Panel>
          )}
          {data?.results.map(l => <LawyerRow key={l.id} l={l} base={base} />)}
          {guide?.count > 0 && (
            <Panel pad className="directory-guide">
              <h4>{t("Narx yo'riqnomasi")}{f.area && " · " + t(AREAS[f.area])}</h4>
              <strong>{money(guide.typical_from)} – {money(guide.typical_to)}</strong>
              <p className="small muted">{t(guide.note)}</p>
            </Panel>
          )}
          {data?.ranking_criteria?.length > 0 && (
            <p className="xs muted directory-ranking"><Info size={15} aria-hidden />
              <span>{t("Saralash mezonlari")} · {data.ranking_criteria.map(value => t(value)).join(", ")}</span>
            </p>
          )}
          {isPublic && <Footer />}
        </div>
      </div>
      <Modal open={showFilters} onClose={() => setShowFilters(false)} title={t("Filtrlar")}>
        {fields}
        <div className="directory-actions">
          {clear}
          <Button variant="primary" onClick={() => setShowFilters(false)}>{t("Tayyor")}</Button>
        </div>
      </Modal>
    </div>
  );
}


export function LawyerProfile() {
  const t = useT();
  const { id } = useParams();
  const go = useNavigate();
  const loc = useLocation();
  const [sp] = useSearchParams();
  const { user } = useAuth();
  const inApp = loc.pathname.startsWith("/app");
  const { data: p, loading, error } = useApi(`/providers/${id}/`);
  const slots = useApi(`/providers/${id}/slots/`);
  const [pkg, setPkg] = useState(null);
  const [day, setDay] = useState(null);
  const [slot, setSlot] = useState(null);
  const [counterparty, setCounterparty] = useState(sp.get("counterparty") || "");
  const [booking, setBooking] = useState(null);
  const [err, setErr] = useState(null);
  const [busy, setBusy] = useState(false);

  const byDay = useMemo(() => {
    const m = new Map();
    for (const s of slots.data || []) { const k = tashkentDayKey(s.start); if (!m.has(k)) m.set(k, []); m.get(k).push(s); }
    return m;
  }, [slots.data]);
  const days = [...byDay.keys()];
  const curDay = day || days[0];
  const selPkg = pkg || p?.packages?.find((x) => !x.requires_agreement && !x.is_urgent) || p?.packages?.[0];

  const hold = async () => {
    if (!user) { go(`/login?next=${encodeURIComponent(`/app/lawyers/${id}`)}`); return; }
    setBusy(true); setErr(null);
    try {
      const b = await post("/bookings/", { slot: slot.id, package: selPkg.id, counterparty, area: sp.get("area") || p.areas[0],
        conversation_id: sp.get("conversation") || undefined }, { idem: idemKey() });
      setBooking(b);
    } catch (e) {
      setErr(e instanceof ApiError ? e : new Error(e.message));
      slots.reload();
    } finally { setBusy(false); }
  };
  const releaseHold = () => {
    // "Orqaga" — ushlangan vaqtni darhol bo'shatamiz (boshqa mijozlar uchun)
    if (booking?.status === "held") post(`/bookings/${booking.id}/cancel/`, { reason: "Mijoz tasdiqlamadi" }).catch(() => {});
    setBooking(null); slots.reload();
  };
  const confirm = async () => {
    setBusy(true);
    try {
      const r = await post(`/bookings/${booking.id}/confirm/`, {});
      if (r.payment.checkout_url.startsWith("/")) go(r.payment.checkout_url);
      else window.location.assign(r.payment.checkout_url);
    } catch (e) { setErr(e); if (e.status === 410) { setBooking(null); slots.reload(); } } finally { setBusy(false); }
  };

  if (loading) return <Loading rows={6} />;
  if (error) return <div className="wrap" style={{ padding: 32 }}><Empty title={t("Profil topilmadi")}>{t("Advokat tasdiqlanmagan yoki profil yopilgan.")}</Empty></div>;
  return (
    <div className={inApp ? "" : "wrap"} style={inApp ? undefined : { padding: "32px 24px 64px" }}>
      <div className="doc-view">
        <div className="stack" style={{ "--gap": "20px" }}>
          <Panel pad>
            <div className="row top" style={{ "--gap": "18px", flexWrap: "nowrap" }}>
              <LawyerAvatar provider={p} size={104} />
              <div className="grow stack" style={{ "--gap": "6px" }}>
                <h1 style={{ fontSize: "var(--fs-2xl)" }}>{t(p.name)}</h1>
                <div className="muted">{t(p.provider_type_label)} · {t(p.formation)}</div>
                <div className="row" style={{ "--gap": "6px" }}>
                  {p.is_demo && <Badge>{t("Namuna profil")}</Badge>}
                  {p.areas.map((a) => <Badge key={a} tone="blue">{t(AREAS[a] || a)}</Badge>)}
                  {p.langs.map((l) => <Badge key={l}>{t(LANGS[l] || l)}</Badge>)}
                  <Badge icon={MapPin}>{p.regions.map((value) => t(value)).join(", ")}</Badge>
                </div>
              </div>
              <Stamp size={104} top="LITSENZIYA TEKSHIRILDI" bottom={p.license_no} center="✓" sub={d(p.verified_at)} />
            </div>
            <p style={{ marginTop: 16 }}>{t(p.bio)}</p>
            <div className="row small muted" style={{ marginTop: 12, "--gap": "18px" }}>
              <span className="row" style={{ "--gap": "5px" }}><Star size={15} />{p.rating} · {p.reviews_count} {t("tekshirilgan sharh")}</span>
              <span className="row" style={{ "--gap": "5px" }}><Clock size={15} />{t("odatda")} {p.response_minutes} {t("daqiqada javob")}</span>
              <span>{t(p.education)}</span>
            </div>
            <p className="xs muted" style={{ marginTop: 8 }}>{t("Keyingi reestr tekshiruvi")}: {d(p.next_check_at)}</p>
          </Panel>

          <Panel title={t("Sharhlar")}>
            <div className="list">
              {p.reviews.length === 0 && <p className="muted small" style={{ padding: 20 }}>{t("Hali sharh yo'q.")}</p>}
              {p.reviews.map((r) => (
                <div key={r.id} style={{ padding: "14px 20px" }}>
                  <div className="row between"><b>{"★".repeat(r.score)}<span className="muted">{"★".repeat(5 - r.score)}</span></b><span className="xs muted">{r.client} · {d(r.created_at)}</span></div>
                  <p style={{ marginTop: 4 }}>{t(r.text)}</p>
                  {r.reply && <p className="small" style={{ marginTop: 8, paddingLeft: 12, borderLeft: "2px solid var(--stamp)" }}><b>{t("Advokat javobi")}:</b> {r.reply}</p>}
                </div>
              ))}
            </div>
          </Panel>
        </div>

        <div className="stack" style={{ position: "sticky", top: 84 }}>
          <Panel title={t("Konsultatsiyaga yozilish")}>
            <div className="panel-body stack" style={{ "--gap": "16px" }}>
              <div className="stack" style={{ "--gap": "8px" }}>
                {p.packages.map((x) => (
                  <label key={x.id} className="check" style={{ padding: 12, border: `1px solid ${selPkg?.id === x.id ? "var(--stamp)" : "var(--rule)"}`, borderRadius: 12, background: selPkg?.id === x.id ? "var(--stamp-tint)" : "transparent" }}>
                    <input type="radio" name="pkg" checked={selPkg?.id === x.id} onChange={() => setPkg(x)} />
                    <span className="grow">
                      <span className="row between"><b>{t(x.title)}</b><b className="nowrap">{money(x.price)}</b></span>
                      <span className="xs muted" style={{ display: "block" }}>{t(x.scope)}</span>
                      <span className="xs muted">{x.modes.map((m) => t(MODES[m] || m)).join(", ")}{x.requires_agreement ? ` · ${t("yozma shartnoma bilan")}` : ""}</span>
                    </span>
                  </label>
                ))}
              </div>
              <div>
                <div className="small" style={{ fontWeight: 600, marginBottom: 8 }}>{t("Kun")}</div>
                <div className="days">
                  {days.slice(0, 10).map((k) => {
                    const dd = new Date(`${k}T12:00:00`);
                    return (
                      <button key={k} className={`day ${curDay === k ? "on" : ""}`} onClick={() => { setDay(k); setSlot(null); }}>
                        <span>{t(WEEKDAYS[dd.getDay()])}</span><b>{dd.getDate()}</b><span>{byDay.get(k).length} {t("vaqt")}</span>
                      </button>
                    );
                  })}
                  {days.length === 0 && <p className="small muted">{t("Yaqin 14 kunda bo'sh vaqt yo'q.")}</p>}
                </div>
              </div>
              {curDay && (
                <div className="slots">
                  {(byDay.get(curDay) || []).map((s) => (
                    <button key={s.id} className={`slot ${slot?.id === s.id ? "on" : ""}`} onClick={() => setSlot(s)}>{hm(s.start)}</button>
                  ))}
                </div>
              )}
              <Field label={t("Qarshi taraf (ixtiyoriy)")} hint={t("Manfaatlar to'qnashuvini tekshirish uchun.")}>
                <input className="input" value={counterparty} onChange={(e) => setCounterparty(e.target.value)} />
              </Field>
              {err && (
                <Note tone="danger">
                  {err.message}
                  {err.body?.nearby?.length > 0 && <div className="row" style={{ "--gap": "6px", marginTop: 8 }}>
                    {err.body.nearby.map((n) => <button key={n.id} className="chip" onClick={() => { setSlot(n); setErr(null); }}>{d(n.start)} {hm(n.start)}</button>)}</div>}
                  {err.body?.alternatives?.length > 0 && <div className="stack" style={{ "--gap": "4px", marginTop: 8 }}>
                    {err.body.alternatives.map((a) => <Link key={a.id} to={`/app/lawyers/${a.id}`}>{a.name}</Link>)}</div>}
                </Note>
              )}
              <Button variant="primary" size="lg" disabled={!slot || !selPkg} loading={busy && !booking} onClick={hold}>
                {slot ? `${t("Band qilish")}: ${d(slot.start)} ${hm(slot.start)}` : t("Vaqtni tanlang")}
              </Button>
              <p className="xs muted">{t("Vaqt 10 daqiqaga siz uchun ushlab turiladi. Pul faqat tasdiqlashdan keyin yechiladi.")}</p>
            </div>
          </Panel>
        </div>
      </div>

      <Modal open={!!booking} onClose={releaseHold} title={t("Bronni tasdiqlash")}>
        {booking && (
          <div className="stack" style={{ "--gap": "16px" }}>
            <div className="row between" style={{ background: "var(--paper)", padding: 12, borderRadius: 12 }}>
              <span className="small">{t("Vaqt siz uchun ushlab turilibdi")}</span>
              <Countdown until={booking.hold_expires_at} onEnd={() => { setErr(new Error(t("Ushlash muddati tugadi. Vaqtni qayta tanlang."))); setBooking(null); slots.reload(); }} />
            </div>
            <div className="grid g2" style={{ "--gap": "10px" }}>
              <div><div className="xs muted">{t("Advokat")}</div><b>{booking.provider.name}</b></div>
              <div><div className="xs muted">{t("Vaqt")}</div><b>{d(booking.slot.start)} {hm(booking.slot.start)}</b></div>
              <div><div className="xs muted">{t("Paket")}</div><b>{t(booking.package.title)}</b></div>
              <div><div className="xs muted">{t("Narx")}</div><b className="serif" style={{ fontSize: 22 }}>{money(booking.price)}</b></div>
            </div>
            <div className="small"><b>{t("Paket ichida")}:</b> {t(booking.package.scope)} {booking.package.includes.map((value) => t(value)).join(", ")}.</div>
            <Note icon={Video}>{t(booking.cancellation_policy.text)}</Note>
            {booking.price > 0 && <div className="row" style={{flexWrap:"nowrap", alignItems:"flex-start"}}>
              <ShieldCheck size={21} style={{ flexShrink:0, color:"var(--ok)" }} />
              <div><b>{t("To'lov")}</b>
                <p className="small muted">{t("Keyingi sahifada summani va to‘lov oluvchini tekshiring.")}</p>
              </div>
            </div>}
            {err && <Note tone="warn">{err.message}</Note>}
            <div className="row" style={{ justifyContent: "flex-end" }}>
              <Button onClick={releaseHold}>{t("Orqaga")}</Button>
              <Button variant="primary" loading={busy} onClick={confirm} icon={ShieldCheck}>{t("Tasdiqlash va to'lash")}</Button>
            </div>
          </div>
        )}
      </Modal>
    </div>
  );
}
