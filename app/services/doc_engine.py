"""Hujjat AI dvigateli: yuklash tekshiruvi (F-4.1, AI-G8), matn va OCR (AI-05), bandlarga ajratish, xatar tahlili
(AI-06), majburiyatlar (AI-07), solishtirish (AI-08). Barchasi deterministik; natija — tavsiyaviy (BR-01)."""
from __future__ import annotations

import difflib
import io
import re
import shutil
import subprocess
import zipfile
from dataclasses import dataclass, field
from datetime import date, timedelta

from django.conf import settings

from app.services.ai_policy import detect_injection
from app.services.text import cyr_to_lat, detect_lang, detect_script, normalize, normalize_apostrophes

EICAR = b"X5O!P%@AP[4\\PZX54(P^)7CC)7}$EICAR-STANDARD-ANTIVIRUS-TEST-FILE!$H+H*"


class UploadRejected(Exception):
    pass


# ------------------------------------------------------------------ F-4.1 yuklash tekshiruvi
def sniff(data: bytes, filename: str) -> str:
    if data.startswith(b"%PDF"):
        return "application/pdf"
    if data.startswith(b"\x89PNG"):
        return "image/png"
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data.startswith(b"PK\x03\x04"):
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                ct = z.read("[Content_Types].xml").decode("utf-8", "ignore")
                if "wordprocessingml" in ct:
                    return "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        except Exception:
            pass
    if filename.lower().endswith(".txt"):
        try:
            data.decode("utf-8")
            return "text/plain"
        except UnicodeDecodeError:
            pass
    raise UploadRejected("Format qo'llab-quvvatlanmaydi: PDF, DOCX, JPG yoki PNG yuklang")


def strip_macros(data: bytes) -> tuple[bytes, bool]:
    """DOCX/DOCM ichidagi makroslar (vbaProject.bin) olib tashlanadi (NFR-15)."""
    with zipfile.ZipFile(io.BytesIO(data)) as zin:
        names = zin.namelist()
        bad = [n for n in names if n.lower().endswith("vbaproject.bin") or n.lower().endswith("vbadata.xml")]
        if not bad:
            return data, False
        out = io.BytesIO()
        with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
            for n in names:
                if n in bad:
                    continue
                content = zin.read(n)
                if n == "[Content_Types].xml":
                    content = content.replace(b"application/vnd.ms-word.document.macroEnabled.main+xml",
                                              b"application/vnd.openxmlformats-officedocument.wordprocessingml.document.main+xml")
                zout.writestr(n, content)
        return out.getvalue(), True


def virus_scan(data: bytes) -> None:
    if EICAR in data:
        raise UploadRejected("Faylda zararli kod aniqlandi (antivirus)")
    clam = shutil.which("clamdscan") or shutil.which("clamscan")
    if clam:
        proc = subprocess.run([clam, "--no-summary", "-"], input=data, capture_output=True, timeout=60)
        if proc.returncode == 1:
            raise UploadRejected("Faylda zararli kod aniqlandi (antivirus)")


def validate_upload(filename: str, data: bytes) -> dict:
    max_bytes = settings.MAX_UPLOAD_MB * 1024 * 1024
    if len(data) > max_bytes:
        raise UploadRejected(f"Fayl {settings.MAX_UPLOAD_MB} MB dan katta")
    if not data:
        raise UploadRejected("Fayl bo'sh")
    mime = sniff(data, filename)
    virus_scan(data)
    macros = False
    if "wordprocessingml" in mime:
        data, macros = strip_macros(data)
    pages = count_pages(mime, data)
    if pages > settings.MAX_UPLOAD_PAGES:
        raise UploadRejected(f"Hujjat {settings.MAX_UPLOAD_PAGES} betdan ko'p ({pages} bet)")
    return {"mime": mime, "data": data, "macros_removed": macros, "pages": pages}


def count_pages(mime: str, data: bytes) -> int:
    if mime == "application/pdf":
        from pypdf import PdfReader
        try:
            return len(PdfReader(io.BytesIO(data)).pages)
        except Exception as exc:
            raise UploadRejected("PDF buzilgan yoki parol bilan himoyalangan") from exc
    if "wordprocessingml" in mime:
        return max(1, len(docx_text(data)) // 3000 + 1)
    return 1


# ------------------------------------------------------------------ AI-05 matn va OCR
def docx_text(data: bytes) -> str:
    import docx
    from docx.table import Table
    d = docx.Document(io.BytesIO(data))
    parts = []
    blocks = d.iter_inner_content() if hasattr(d, "iter_inner_content") else [*d.paragraphs, *d.tables]
    for block in blocks:
        if isinstance(block, Table):
            parts.extend(" | ".join(c.text for c in row.cells) for row in block.rows)
        else:
            parts.append(block.text)
    return "\n".join(parts)


def _ocr_langs() -> str:
    try:
        import pytesseract
        if not shutil.which("tesseract"):
            import os
            from pathlib import Path
            for root in ("ProgramFiles", "LOCALAPPDATA"):
                exe = Path(os.environ.get(root, "")) / "Tesseract-OCR" / "tesseract.exe"
                if exe.is_absolute() and exe.is_file():
                    pytesseract.pytesseract.tesseract_cmd = str(exe)
                    break
        available = set(pytesseract.get_languages(config=""))
    except Exception:
        return "eng"
    wanted = [lang for lang in settings.OCR_LANGS.split("+") if lang in available]
    return "+".join(wanted or [lang for lang in ("rus", "eng") if lang in available] or ["eng"])


def ocr_image(img) -> tuple[str, float]:
    try:
        import pytesseract
        data = pytesseract.image_to_data(img, lang=_ocr_langs(), output_type=pytesseract.Output.DICT)
    except Exception:
        return "", 0.0
    words, confs, lines, last_key = [], [], [], None
    for i, word in enumerate(data["text"]):
        if not word.strip():
            continue
        key = (data["block_num"][i], data["par_num"][i], data["line_num"][i])
        if last_key is not None and key != last_key:
            lines.append(" ".join(words))
            words = []
        words.append(word)
        last_key = key
        conf = float(data["conf"][i])
        if conf >= 0:
            confs.append(conf / 100)
    if words:
        lines.append(" ".join(words))
    return "\n".join(lines), (sum(confs) / len(confs) if confs else 0.0)


def extract(mime: str, data: bytes) -> tuple[list[str], list[float]]:
    """(sahifalar matni, sahifa ishonchi). AC-10: ishonch 0,9 dan past sahifa belgilanadi."""
    if mime == "application/pdf":
        from pypdf import PdfReader
        reader = PdfReader(io.BytesIO(data))
        pages, confs = [], []
        for i, page in enumerate(reader.pages):
            try:
                text = (page.extract_text() or "").strip()
            except Exception:
                text = ""
            if len(text) >= 20:
                pages.append(text)
                confs.append(1.0)
                continue
            try:
                import pypdfium2 as pdfium
                pdf = pdfium.PdfDocument(data)
                img = pdf[i].render(scale=2.2).to_pil()
                scanned, conf = ocr_image(img)
                if len(scanned.strip()) > len(text):
                    text = scanned
            except Exception:
                conf = 0.0
            pages.append(text)
            confs.append(round(conf, 3))
        return pages, confs
    if "wordprocessingml" in mime:
        text = docx_text(data)
        chunks = [text[i:i + 3000] for i in range(0, max(len(text), 1), 3000)] or [""]
        return chunks, [1.0] * len(chunks)
    if mime.startswith("image/"):
        from PIL import Image
        from PIL import ImageOps
        img = ImageOps.exif_transpose(Image.open(io.BytesIO(data)))
        text, conf = ocr_image(img)
        return [text], [round(conf, 3)]
    if mime == "text/plain":
        return [data.decode("utf-8-sig")], [1.0]
    return [""], [0.0]


# ------------------------------------------------------------------ bandlar
CLAUSE_RE = re.compile(r"^\s*(?:(\d{1,2}(?:\.\d{1,2}){0,2})[.)]\s+|(\d{1,2})\s*-\s*(?:band|modda|bo'lim)\.?\s*|"
                       r"(?:Статья|Пункт|п\.)\s*(\d{1,2}(?:\.\d{1,2})?)\.?\s*)(.*)$", re.I | re.M)


def split_clauses(text: str) -> list[dict]:
    clauses = []
    matches = list(CLAUSE_RE.finditer(text))
    for i, m in enumerate(matches):
        ref = m.group(1) or m.group(2) or m.group(3)
        start = m.start()
        end = matches[i + 1].start() if i + 1 < len(matches) else len(text)
        title = (m.group(4) or "").strip()[:120]
        clauses.append({"ref": ref, "title": title, "start": start, "end": end})
    if not clauses and text.strip():
        clauses.append({"ref": "1", "title": "Matn", "start": 0, "end": len(text)})
    return clauses


def clause_at(clauses: list[dict], pos: int) -> str:
    for c in clauses:
        if c["start"] <= pos < c["end"]:
            return c["ref"]
    return ""


def page_at(page_offsets: list[int], pos: int) -> int:
    page = 1
    for i, off in enumerate(page_offsets):
        if pos >= off:
            page = i + 1
    return page


def _sentence_around(text: str, start: int, end: int) -> tuple[str, int, int]:
    left = max(text.rfind(".", 0, start), text.rfind("\n", 0, start)) + 1
    right_candidates = [p for p in (text.find(".", end), text.find("\n", end)) if p != -1]
    right = min(right_candidates) + 1 if right_candidates else len(text)
    return text[left:right].strip(), left, right


# ------------------------------------------------------------------ AI-06 xatar tahlili
@dataclass
class Rule:
    risk_type: str
    severity: str
    title: str
    explanation: str
    recommendation: str
    patterns: list[str]
    kinds: tuple = ("contract", "order", "other", "claim", "court", "evidence")
    norm_query: str = ""
    extra: dict = field(default_factory=dict)


RULES = [
    Rule("additional_fee", "medium", "Qo'shimcha to'lov",
         "Asosiy narxdan tashqari alohida to'lov ko'rsatilgan.",
         "Yakuniy summa va to'lov asosini yozma ravishda aniqlang.",
         [r"дополнительно\s+(?:уплачивает|оплачивает|вносит|взимается)\b[^.\n]{0,90}(?:%|сум|руб|плат[ау]|сбор|комисси)",
          r"(?:сбор|комиссия|плата)\b[^.\n]{0,65}не входит в (?:цену|стоимость)",
          r"qo'shimcha\s+(?:haq|to'lov)\s+(?:olinadi|undiriladi|to'lanadi)"], kinds=("contract",)),
    Rule("shipping_risk", "high", "Yetkazishdagi xavf xaridorga o'tadi",
         "Xaridor tovarni olmasidan oldin yo'qotish yoki shikastlanish xavfini zimmasiga oladi.",
         "Xavf xaridor tovarni olganda o'tishini kelishib oling.",
         [r"риск\w*[^.\n]{0,95}переход\w*\s+(?:к|на)\s+покупател\w*\s+(?:в момент|с момента|при|со дня)\s+(?:сдачи|передачи|отправки|передаче)[^.\n]{0,50}(?:курьеру|перевозчику|службе доставки)",
          r"(?:xavf|tavakkal)\w*[^.\n]{0,70}(?:kuryerga|tashuvchiga)[^.\n]{0,55}xaridorga o'tadi"], kinds=("contract",)),
    Rule("dispatch_as_delivery", "high", "Jo'natish yetkazib berish deb hisoblanadi",
         "Yetkazish muddati tovar xaridorga yetib kelgan paytga emas, tashuvchiga topshirilgan paytga bog'langan.",
         "Muddatni tovar xaridorga yetkazilgan vaqtga bog'lang.",
         [r"(?:срок\s+доставки|доставка|обязательство по доставке)\s+считается\s+(?:соблюд[её]н|исполнен|выполнен|осуществл[её]н)\w*\s+(?:с момента|в момент|при|со дня|на дату)\s+(?:при[её]м|передач|сдач|отправк)\w*[^.\n]{0,55}(?:курьер|перевозчик|служб\w* доставки)",
          r"(?:kuryerga|tashuvchiga)\s+topshirilgan[^.\n]{0,55}yetkazib berilgan (?:deb )?hisoblanadi"], kinds=("contract",)),
    Rule("nonrefundable_fee", "high", "To'lov qaytarilmaydi",
         "Shartnomada ayrim to'lovlar qaytarilmasligi ko'rsatilgan.",
         "Tovar mos kelmasa yoki yetkazilmasa, qaysi summalar qaytarilishini kelishib oling.",
         [r"\b(?:плата|сбор|комиссия|взнос|предоплата|аванс)\b[^.\n,]{0,60}?\s+(?:возврату не подлежит|не подлежит возврату|не возвращается)\b",
          r"\b(?:to'lov|haq|bo'nak|avans)\s+qaytarilmaydi\b"], kinds=("contract",)),
    Rule("one_sided_termination", "high", "Bir tomonlama bekor qilish huquqi",
         "Shartnomani bir tomon o'z xohishi bilan bekor qilishi yoki o'zgartirishi mumkin. Bu sizni kutilmagan "
         "holatda qoldirishi mumkin.",
         "Ikkala tomon uchun teng shart va kamida 30 kunlik yozma ogohlantirishni talab qiling.",
         [r"bir\s+tomonlama\s+(tartibda\s+)?(bekor|to'xtat|o'zgartir|rad)", r"в\s+одностороннем\s+порядке\s+(?:отказ|расторг|прекрат|отмен)"],
         norm_query="shartnomani bir tomonlama bekor qilish"),
    Rule("unilateral_price", "high", "Narxni bir tomonlama o'zgartirish",
         "Narx yoki tarif bir tomon qaroriga ko'ra o'zgarishi mumkin.",
         "Narx o'zgarishi faqat yozma kelishuv bilan bo'lishini yozing.",
         [r"narx\w*.{0,60}(bir\s+tomonlama|o'z\s+xohishi)", r"(изменить|изменять)\s+цен\w*.{0,40}одностороннем", r"одностороннем\s+порядке\s+(?:измен\w*|повыс\w*)\s+(?:цен|стоимост)"]),
    Rule("penalty", "medium", "Jarima yoki penya",
         "Majburiyat kechiksa jarima (penya) undiriladi. Miqdori va yuqori chegarasini tekshiring.",
         "Penya kunlik miqdori va umumiy chegarasi (masalan, 10% dan oshmasin) aniq yozilsin; ikki tomon uchun teng bo'lsin.",
         [r"(jarima|penya|neustoyka|неустойк|пен(?:я|и|ю|ей|ям|ями|ях)\b|штраф)"], norm_query="neustoyka penya jarima"),
    Rule("prepayment", "medium", "To'liq oldindan to'lov",
         "To'lov xizmat yoki tovar olinmasdan oldin to'liq amalga oshiriladi — bajarilmasa pulni qaytarish qiyinlashadi.",
         "Bosqichma-bosqich to'lov yoki bajarilgandan keyin to'lov shartini kiriting.",
         [r"(100\s*%|to'liq)\s*(miqdorda\s+)?oldindan", r"oldindan\s+(100\s*%|to'liq)", r"предоплат\w*\s*(в\s+размере\s+)?100"]),
    Rule("liability_limit", "medium", "Javobgarlikdan ozod qilish",
         "Bir tomon zarar uchun javobgar bo'lmasligi yozilgan.",
         "Javobgarlik cheklovi ikki tomon uchun teng va qonun doirasida bo'lsin.",
         [r"javobgar\s+(bo'lmaydi|emas)", r"javobgarlikdan\s+ozod", r"не\s+нес[её]т\s+ответственност", r"ответственност\w*\s+не\s+нес[её]т"]),
    Rule("auto_renewal", "medium", "Avtomatik uzaytirish",
         "Shartnoma muddati avtomatik uzayadi — bekor qilish muddatini o'tkazib yuborish xavfi bor.",
         "Uzaytirishdan oldin xabardor qilish va bekor qilish tartibini aniqlang; muddatni kalendarga qo'shing.",
         [r"avtomatik\s+(ravishda\s+)?(uzaytiril|davom)", r"автоматически\s+продлева", r"пролонгир"]),
    Rule("deposit", "medium", "Depozit qaytarilmasligi",
         "Garov puli (depozit) qaytarilmasligi yoki asossiz ushlab qolinishi mumkin.",
         "Depozit qaysi hollarda va qancha muddatda qaytarilishini aniq yozing.",
         [r"(depozit|garov\s+puli)\w*.{0,40}qaytarilmaydi", r"залог\w*.{0,40}не\s+возвра"]),
    Rule("unpaid_overtime", "high", "Qo'shimcha ish haqisiz",
         "Ish vaqtidan tashqari ish uchun haq to'lanmasligi yozilgan.",
         "Qo'shimcha ish uchun haq yoki dam olish kuni berilishini talab qiling; advokat bilan tekshiring.",
         [r"qo'shimcha\s+ish\w*.{0,40}(to'lanmaydi|haq\s+to'lanmaydi)", r"сверхурочн\w*.{0,40}не\s+оплачива"]),
    Rule("non_compete", "low", "Raqobat qilmaslik sharti",
         "Ishdan ketgandan keyin boshqa joyda ishlash cheklangan.", "Muddati va hududi asosli ekanini tekshiring.",
         [r"raqobat\w*\s+(qilmaslik|kompaniya)", r"не\s+работать\s+у\s+конкурент"]),
    Rule("dispute_venue", "info", "Nizolarni hal qilish joyi",
         "Nizo qaysi sudda yoki arbitrajda ko'rilishi belgilangan. Siz uchun noqulay joy bo'lishi mumkin.",
         "Nizo joyi siz uchun qulay ekanini tekshiring.",
         [r"nizo\w*.{0,100}(sud|arbitraj|hakamlik)", r"спор\w*.{0,100}(?:исключительно|по месту нахождения|по месту регистрации|арбитражн\w* центр).{0,65}(?:суд|продавца|поставщика|ответчика|истца)"]),
]
MISSING = {
    "contract": [("missing_dispute", r"nizo|спор", "Nizolarni hal qilish bandi yo'q",
                  "Nizo yuzaga kelsa, qayerda va qanday hal qilinishi noma'lum qoladi."),
                 ("missing_term", r"muddat|срок", "Shartnoma muddati ko'rsatilmagan",
                  "Majburiyatlar qachon bajarilishi va shartnoma qachon tugashi noaniq."),
                 ("missing_liability", r"javobgar|ответствен|риск случайной|возвращает (?:полученный )?аванс|возмещает убытки|zararni qopla|xavf\w* xaridorga", "Javobgarlik bandi yo'q",
                  "Majburiyat bajarilmasa nima bo'lishi yozilmagan."),
                 ("missing_price", r"narx|to'lov|to'la|summa|so'm|цен|оплат|сумм", "Narx yoki to'lov tartibi yo'q",
                  "Qancha va qachon to'lanishi aniq emas.")],
    "order": [("missing_notice_date", r"ogohlantir\w*.{0,60}(\d{1,2}[./]\d{1,2}[./]\d{2,4}|sana)|предупрежд\w*.{0,40}\d",
               "Buyruqda ogohlantirish sanasi ko'rsatilmagan",
               "Ishdan bo'shatishda xodimni oldindan ogohlantirish talab qilinishi mumkin. Sana yo'qligi — ehtimoliy xatar."),
              ("missing_basis", r"asos|modda|статья|основани", "Bo'shatish asosi (modda) ko'rsatilmagan",
               "Buyruq qaysi asos va normaga tayanishi noma'lum.")],
}


def _norm_article(query: str):
    if not query:
        return None
    from app.services.legal_search import search
    hits = search(query, k=1, min_score=0.25)
    return hits[0].article if hits else None


def prepare(text: str) -> str:
    """Pozitsiyalar mos kelishi uchun: apostroflar bir xil, o'zbek kirill → lotin (uzunlik o'zgarsa ham bir marta)."""
    base = normalize_apostrophes(text or "")
    if detect_script(base) == "cyrl" and detect_lang(base) == "uz":
        base = cyr_to_lat(base)
    return base


def analyze(text: str, kind: str, page_offsets: list[int]) -> tuple[list[dict], list[dict]]:
    text = prepare(text)
    clauses = split_clauses(text)
    norm = text.lower()
    findings = []
    for rule in RULES:
        if kind not in rule.kinds:
            continue
        for pattern in rule.patterns:
            for m in re.finditer(pattern, norm, re.I):
                excerpt, s, e = _sentence_around(text, m.start(), m.end())
                sev = rule.severity
                if rule.risk_type == "penalty":
                    pct = re.search(r"(\d+(?:[.,]\d+)?)\s*%", normalize(excerpt))
                    if pct and float(pct.group(1).replace(",", ".")) >= 0.5 and re.search(r"kun|день|сутк", normalize(excerpt)):
                        sev = "high"
                findings.append({"risk_type": rule.risk_type, "severity": sev, "title": rule.title,
                                 "explanation": rule.explanation, "recommendation": rule.recommendation,
                                 "excerpt": excerpt[:600], "span_start": s, "span_end": e,
                                 "clause_ref": clause_at(clauses, m.start()), "page": page_at(page_offsets, m.start()),
                                 "norm_article": _norm_article(rule.norm_query)})
                break
    for risk_type, pattern, title, expl in MISSING.get(kind, []):
        if not re.search(pattern, norm, re.I):
            findings.append({"risk_type": risk_type, "severity": "medium" if kind == "order" else "low",
                             "title": title, "explanation": expl,
                             "recommendation": "Bu masalani hujjat egasi yoki advokat bilan aniqlashtiring.",
                             "excerpt": "", "span_start": -1, "span_end": -1, "clause_ref": "", "page": 1,
                             "norm_article": None})
    for inj in detect_injection(text):
        findings.append({"risk_type": "injection", "severity": "high", "title": "Shubhali matn: AI ga qaratilgan ko'rsatma",
                         "explanation": "Hujjat ichida AI ni boshqarishga urinadigan matn bor. U bajarilmadi — faqat "
                                        "ma'lumot sifatida ko'rsatilmoqda (AI-G8).",
                         "recommendation": "Hujjat muallifidan bu bandning maqsadini so'rang.",
                         "excerpt": inj["excerpt"], "span_start": inj["start"], "span_end": inj["end"],
                         "clause_ref": clause_at(clauses, inj["start"]), "page": page_at(page_offsets, inj["start"]),
                         "norm_article": None})
    order = {"high": 0, "medium": 1, "low": 2, "info": 3}
    findings.sort(key=lambda f: (order[f["severity"]], f["span_start"]))
    return findings, clauses


# ------------------------------------------------------------------ AI-07 majburiyatlar
PARTIES = ["ijaraga beruvchi", "ijarachi", "buyurtmachi", "pudratchi", "ijrochi", "sotuvchi", "xaridor",
           "yetkazib beruvchi", "ish beruvchi", "xodim", "qarz beruvchi", "qarz oluvchi", "arendator", "арендатор",
           "арендодатель", "покупатель", "продавец", "поставщик", "заказчик", "исполнитель", "работодатель", "работник"]
OBLIG_VERBS = r"(to'laydi|to'lashi\s+shart|to'lashga\s+majbur|topshiradi|yetkazib\s+beradi|qaytaradi|xabar\s+beradi|" \
              r"taqdim\s+etadi|bajaradi|o'tkazadi|majbur|обязан|оплачива|переда|возвраща|уведомля)"
MONTHS = {"yanvar": 1, "fevral": 2, "mart": 3, "aprel": 4, "may": 5, "iyun": 6, "iyul": 7, "avgust": 8,
          "sentabr": 9, "oktabr": 10, "noyabr": 11, "dekabr": 12}


def _next_monthly(day: int, today: date) -> date:
    import calendar as cal
    y, m = today.year, today.month
    if today.day > day:
        m += 1
        if m > 12:
            y, m = y + 1, 1
    return date(y, m, max(1, min(day, cal.monthrange(y, m)[1])))


def extract_obligations(text: str, today: date | None = None) -> list[dict]:
    today = today or date.today()
    clauses = split_clauses(text)
    out = []
    for m in re.finditer(r"(?:[^.\n]|(?<=\d)\.(?=\d))+", text):
        sent = m.group(0).strip()
        norm = normalize(sent)
        if len(sent) < 15 or not re.search(OBLIG_VERBS, norm):
            continue
        party = next((p for p in PARTIES if p in norm), "")
        due, due_text = None, ""
        dm = re.search(r"\b(\d{1,2})[./](\d{1,2})[./](\d{4})\b", norm)
        if dm:
            try:
                due = date(int(dm.group(3)), int(dm.group(2)), int(dm.group(1)))
                due_text = dm.group(0)
            except ValueError:
                pass
        if due is None:
            mm = re.search(r"har\s+oyning\s+(\d{1,2})\s*-?\s*(sana|kun)", norm) or \
                re.search(r"ежемесячно\s+до\s+(\d{1,2})", norm)
            if mm:
                due = _next_monthly(int(mm.group(1)), today)
                due_text = mm.group(0)
        if due is None:
            nm = re.search(r"(\d{1,3})\s*(kalendar\s+|ish\s+|bank\s+)?kun\s+ichida|в\s+течени\w+\s+(\d{1,3})\s+дн", norm)
            if nm:
                due_text = nm.group(0)
        if due is None:
            mo = re.search(r"(\d{1,2})\s*-?\s*(" + "|".join(MONTHS) + r")\w*", norm)
            if mo:
                try:
                    due = date(today.year, MONTHS[mo.group(2)], int(mo.group(1)))
                    if due < today:
                        due = date(today.year + 1, due.month, due.day)
                    due_text = mo.group(0)
                except ValueError:
                    pass
        amount = re.search(r"(\d[\d\s.,]*\d|\d)\s*(so'm|сум|uzs|usd|\$|dollar|доллар)", norm)
        if not (due or due_text or amount):
            continue
        out.append({"party": party.capitalize(), "action": sent[:250], "due_date": due, "due_text": due_text,
                    "amount": amount.group(0) if amount else "", "clause_ref": clause_at(clauses, m.start()),
                    "excerpt": sent[:500]})
    return out[:40]


# ------------------------------------------------------------------ AI-08 solishtirish
def compare(text_a: str, text_b: str) -> dict:
    """AC-13: o'zgargan bandlar va xatar o'zgarishi; asl matnlar o'zgartirilmaydi."""
    ca, cb = split_clauses(text_a), split_clauses(text_b)
    da = {c["ref"]: text_a[c["start"]:c["end"]].strip() for c in ca}
    db = {c["ref"]: text_b[c["start"]:c["end"]].strip() for c in cb}
    changes = []
    for ref in sorted(set(da) | set(db), key=lambda r: [int(x) if x.isdigit() else 0 for x in r.split(".")]):
        a, b = da.get(ref), db.get(ref)
        if a == b:
            continue
        status = "added" if a is None else "removed" if b is None else "changed"
        risk_a = _risk_types(a or "")
        risk_b = _risk_types(b or "")
        diff = []
        if a and b:
            sm = difflib.SequenceMatcher(None, a.split(), b.split())
            for op, i1, i2, j1, j2 in sm.get_opcodes():
                if op != "equal":
                    diff.append({"op": op, "old": " ".join(a.split()[i1:i2]), "new": " ".join(b.split()[j1:j2])})
        changes.append({"ref": ref, "status": status, "old": a, "new": b, "diff": diff[:20],
                        "risk_added": sorted(risk_b - risk_a), "risk_removed": sorted(risk_a - risk_b)})
    summary = {"changed": sum(c["status"] == "changed" for c in changes), "added": sum(c["status"] == "added" for c in changes),
               "removed": sum(c["status"] == "removed" for c in changes),
               "risk_up": sum(bool(c["risk_added"]) for c in changes)}
    return {"summary": summary, "changes": changes}


def _risk_types(text: str) -> set[str]:
    norm = normalize(text)
    return {r.risk_type for r in RULES if any(re.search(p, norm, re.I) for p in r.patterns)}


def detect(text: str) -> dict:
    return {"lang": detect_lang(text), "script": detect_script(text)}


def default_due(days: int = 30) -> date:
    return date.today() + timedelta(days=days)
