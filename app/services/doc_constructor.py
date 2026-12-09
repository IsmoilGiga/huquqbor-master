"""E-5 hujjat konstruktori: dinamik savolnoma (F-5.2), to'liqlik va ziddiyat tekshiruvi (F-5.3),
DOCX/PDF eksport (F-5.5). Bo'sh majburiy maydon bilan davom etilsa — 'QORALAMA' suv belgisi (AC-14)."""
from __future__ import annotations

import io
import re
from datetime import date
from pathlib import Path

from django.conf import settings

PLACEHOLDER = re.compile(r"\{\{\s*([a-z0-9_]+)\s*\}\}")
FONT_DIR = Path(__file__).resolve().parent.parent / "fonts"


def _parse_date(value):
    if isinstance(value, date):
        return value
    try:
        return date.fromisoformat(str(value))
    except (TypeError, ValueError):
        return None


def check(fields: list[dict], rules: list[dict], answers: dict) -> tuple[list[dict], list[dict]]:
    missing, conflicts = [], []
    for f in fields:
        val = answers.get(f["name"])
        if f.get("required") and (val is None or str(val).strip() == ""):
            missing.append({"name": f["name"], "label": f["label"]})
            continue
        if val in (None, ""):
            continue
        if f.get("type") == "date" and _parse_date(val) is None:
            conflicts.append({"fields": [f["name"]], "message": f"{f['label']}: sana noto'g'ri"})
        if f.get("type") == "number":
            try:
                if float(str(val).replace(" ", "").replace(",", ".")) < 0:
                    conflicts.append({"fields": [f["name"]], "message": f"{f['label']}: manfiy bo'lishi mumkin emas"})
            except ValueError:
                conflicts.append({"fields": [f["name"]], "message": f"{f['label']}: son kiriting"})
        if f.get("type") == "phone" and not re.fullmatch(r"\+?\d[\d\s\-()]{8,}", str(val)):
            conflicts.append({"fields": [f["name"]], "message": f"{f['label']}: telefon noto'g'ri"})
    for r in rules or []:
        if r.get("type") == "date_order":
            a, b = _parse_date(answers.get(r["a"])), _parse_date(answers.get(r["b"]))
            if a and b and a > b:
                conflicts.append({"fields": [r["a"], r["b"]], "message": r.get("message", "Sanalar tartibi ziddiyatli")})
        if r.get("type") == "not_future":
            d = _parse_date(answers.get(r["field"]))
            if d and d > date.today():
                conflicts.append({"fields": [r["field"]], "message": r.get("message", "Sana kelajakda bo'lishi mumkin emas")})
        if r.get("type") == "required_if":
            if answers.get(r["if"]) in (True, "ha", "yes", r.get("value")) and not answers.get(r["field"]):
                conflicts.append({"fields": [r["field"]], "message": r.get("message", "Bog'liq maydon to'ldirilmagan")})
    return missing, conflicts


def render(body: str, fields: list[dict], answers: dict) -> str:
    labels = {f["name"]: f for f in fields}

    def repl(m):
        name = m.group(1)
        val = answers.get(name)
        if val in (None, ""):
            return "[____________]"
        f = labels.get(name, {})
        if f.get("type") == "date":
            d = _parse_date(val)
            return d.strftime("%d.%m.%Y") if d else str(val)
        if f.get("type") == "select":
            opt = next((o for o in f.get("options", []) if o.get("value") == val), None)
            return opt["label"] if opt else str(val)
        return str(val)

    return PLACEHOLDER.sub(repl, body)


def export_docx(title: str, body: str, *, draft: bool) -> bytes:
    import docx
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Pt, RGBColor

    d = docx.Document()
    style = d.styles["Normal"]
    style.font.name = "Times New Roman"
    style.font.size = Pt(12)
    if draft:
        hp = d.sections[0].header.paragraphs[0]
        run = hp.add_run("QORALAMA — majburiy maydonlar to'ldirilmagan")
        run.bold = True
        run.font.color.rgb = RGBColor(0xC0, 0x1C, 0x28)
        hp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    for block in body.split("\n"):
        p = d.add_paragraph()
        text = block.strip()
        if text.isupper() and len(text) < 80:
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
            p.add_run(text).bold = True
        elif text.startswith(">>"):
            p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
            p.add_run(text[2:].strip())
        else:
            p.add_run(text)
    fp = d.sections[0].footer.paragraphs[0]
    fp.add_run("HuquqBor konstruktori · advokat tasdiqlagan shablon · tavsiyaviy").font.size = Pt(8)
    out = io.BytesIO()
    d.save(out)
    return out.getvalue()


def export_pdf(title: str, body: str, *, draft: bool) -> bytes:
    from reportlab.lib.pagesizes import A4
    from reportlab.lib.units import mm
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.ttfonts import TTFont
    from reportlab.pdfgen import canvas
    from reportlab.lib.utils import simpleSplit

    if "Serif" not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont("Serif", str(FONT_DIR / "DejaVuSerif.ttf")))
        pdfmetrics.registerFont(TTFont("SerifB", str(FONT_DIR / "DejaVuSerif-Bold.ttf")))
    out = io.BytesIO()
    c = canvas.Canvas(out, pagesize=A4)
    c.setTitle(title)
    width, height = A4
    left, right, top, bottom = 22 * mm, 18 * mm, 20 * mm, 18 * mm

    def decorate():
        if draft:
            c.saveState()
            c.setFillColorRGB(0.85, 0.12, 0.16, alpha=0.16)
            c.setFont("SerifB", 90)
            c.translate(width / 2, height / 2)
            c.rotate(40)
            c.drawCentredString(0, 0, "QORALAMA")
            c.restoreState()
        c.setFont("Serif", 7.5)
        c.setFillColorRGB(0.45, 0.45, 0.5)
        c.drawString(left, 10 * mm, "HuquqBor konstruktori · advokat tasdiqlagan shablon · tavsiyaviy")
        c.drawRightString(width - right, 10 * mm, f"{c.getPageNumber()}-bet")
        c.setFillColorRGB(0, 0, 0)

    decorate()
    y = height - top
    for block in body.split("\n"):
        text = block.strip()
        bold = text.isupper() and 0 < len(text) < 80
        align_right = text.startswith(">>")
        if align_right:
            text = text[2:].strip()
        font = "SerifB" if bold else "Serif"
        size = 12
        lines = simpleSplit(text, font, size, width - left - right) or [""]
        for line in lines:
            if y < bottom + 14:
                c.showPage()
                decorate()
                y = height - top
            c.setFont(font, size)
            if bold:
                c.drawCentredString(width / 2, y, line)
            elif align_right:
                c.drawRightString(width - right, y, line)
            else:
                c.drawString(left, y, line)
            y -= size * 1.45
        y -= 3
    c.save()
    return out.getvalue()
