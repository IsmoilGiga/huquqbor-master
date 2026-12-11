import { useT, useLang } from "../lib/i18n";
import { uzbekExplanation } from "../lib/uz";
import { Note, Panel } from "./ui";

const STATUS = {
  language: "Tanlangan tilda natija olish uchun hujjatni Gemini bilan qayta tekshiring.",
  overloaded: "Gemini serverlari band. Birozdan keyin qayta urinib ko‘ring.",
  credentials: "Gemini API kalitini qabul qilmadi. Server sozlamalarini tekshiring.",
  quota: "Gemini so‘rovlar chegarasiga yetdi. Keyinroq qayta urinib ko‘ring.",
  timeout: "Gemini javobini kutish vaqti tugadi. Qisqaroq hujjat bilan qayta urinib ko‘ring.",
  model: "Tanlangan Gemini modeli mavjud emas.",
  disabled: "Serverda Gemini kaliti sozlanmagan.",
  unreadable: "Hujjat matni o'qilmadi. Matnli nusxani yuklang.",
  unavailable: "Gemini javob bermadi. Tekshiruvni qayta boshlang.",
  off_topic: "Gemini faqat huquqiy hujjatlarni tekshiradi.",
};

export default function ContractReview({ review }) {
  const t = useT();
  const { lang, script } = useLang();
  if (!review) return null;
  const display = value => lang === "uz" && review.language?.startsWith("uz-") ? uzbekExplanation(value, script) : value;
  if (review.status !== "done") return <Note tone="warn">{t(STATUS[review.status])}</Note>;
  // Old analyses can have a language label that did not match the returned prose.
  const prose = [review.summary, ...review.items.flatMap(({ effect, risk, clarify, beneficiary, burdened }) =>
    [effect, risk, clarify, beneficiary, burdened])].filter(Boolean).join(" ");
  const mismatch = lang === "ru"
    ? review.language !== "ru" || /[a-z]{2,}|[ўқғҳ]/i.test(prose)
    : !review.language?.startsWith("uz-") || /\b(the|seller|buyer|contract|shall|payment|delivery)\b/i.test(prose);
  if (mismatch) return <Note tone="warn">{t(STATUS.language)}</Note>;
  const groups = new Map();
  for (const item of review.items) {
    const title = display(item.beneficiary) || t("Ustunlik aniq emas");
    if (!groups.has(title)) groups.set(title, []);
    groups.get(title).push(item);
  }
  return <Panel title={t("Shartlar kimga foydali?")} pad>
    {review.summary && <p style={{lineHeight:1.65, whiteSpace:"pre-line", marginBottom:12}}>{display(review.summary)}</p>}
    {review.partial && <Note tone="warn">{t("Hujjat qisman tekshirildi.")} {review.reviewed_chars} {t("belgi")}</Note>}
    {review.omitted > 0 && <Note>{t("Matnda tasdiqlanmagan ayrim xulosalar ko'rsatilmadi.")}</Note>}
    {!review.items.length && !review.summary && <p>{t("Tomonlar ustunligini baholash uchun yetarli dalil topilmadi.")}</p>}
    {Array.from(groups, ([party, items]) => <section key={party} className="stack" style={{ marginBlock: 16 }}>
      <h3>{party}</h3>
      {items.map((item, i) => <div className="panel" key={i} style={{ padding: 16 }}>
        {item.clause && <span className="small muted">{t("Hujjat bandi")} {item.clause}</span>}
        <blockquote className="quote" style={{ margin: "8px 0" }}>{item.quote}</blockquote>
        <p>{display(item.effect)}</p>
        {item.burdened && <p className="small"><b>{t("Majburiyat yuklangan tomon")}</b> · {display(item.burdened)}</p>}
        {item.risk && <p className="small"><b>{t("Ehtimoliy xavf")}</b> · {display(item.risk)}</p>}
        {item.clarify && <p className="small"><b>{t("Imzolashdan oldin aniqlashtiring")}</b> · {display(item.clarify)}</p>}
      </div>)}
    </section>)}
  </Panel>;
}
