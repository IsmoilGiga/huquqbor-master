import { useT, useLang } from "../lib/i18n";
import { uzbekExplanation } from "../lib/uz";
import { Note, Panel } from "./ui";

const STATUS = {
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
  const groups = new Map();
  for (const item of review.items) {
    const title = display(item.beneficiary) || t("Ustunlik aniq emas");
    if (!groups.has(title)) groups.set(title, []);
    groups.get(title).push(item);
  }
  return <Panel title={t("Shartlar kimga foydali?")} pad>
    {review.partial && <Note tone="warn">{t("Hujjat qisman tekshirildi.")} {review.reviewed_chars} {t("belgi")}</Note>}
    {review.omitted > 0 && <Note>{t("Matnda tasdiqlanmagan ayrim xulosalar ko'rsatilmadi.")}</Note>}
    {!review.items.length && <p>{t("Tomonlar ustunligini baholash uchun yetarli dalil topilmadi.")}</p>}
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
