"""КП по шаблону ПАО «Софтлайн» (Word): логотип и реквизиты слева, «Куда / Исх.» справа, таблица позиций,
условия, подпись, слоган в нижнем колонтитуле. Пустая цена = позиции нет цены на store.softline.ru.
Печать и подпись не вставляются: их ставит ответственный сотрудник после проверки КП."""
import os
from datetime import date, timedelta
from docx import Document
from docx.shared import Pt, Cm, RGBColor
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_TABLE_ALIGNMENT, WD_CELL_VERTICAL_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

VAT = 0.20  # ПО из реестра отечественного ПО часто без НДС — менеджер проверяет
ASSETS = os.path.join(os.path.dirname(__file__), "assets")
FONT = "Tahoma"
COL_W = [Cm(2.6), Cm(8.2), Cm(1.4), Cm(2.6), Cm(2.6), Cm(2.6)]
GREY = RGBColor(0x59, 0x59, 0x59)


def _fmt(x):
    return f"{x:,.2f}".replace(",", " ").replace(".", ",")


def _run(par, text, bold=False, size=10, font=FONT, color=None):
    r = par.add_run(text); r.bold = bold; r.font.size = Pt(size); r.font.name = font
    r._element.rPr.rFonts.set(qn("w:eastAsia"), font)
    if color: r.font.color.rgb = color
    return r


def _p(container, text="", bold=False, size=10, align=None, space_after=0, indent=None):
    par = container.add_paragraph()
    if text: _run(par, text, bold, size)
    if align is not None: par.alignment = align
    par.paragraph_format.space_after = Pt(space_after); par.paragraph_format.space_before = Pt(0)
    if indent is not None: par.paragraph_format.left_indent = indent
    return par


def _cell(cell, text, bold=False, align=WD_ALIGN_PARAGRAPH.LEFT, size=9):
    cell.text = ""; par = cell.paragraphs[0]; par.alignment = align
    _run(par, text, bold, size)
    cell.vertical_alignment = WD_CELL_VERTICAL_ALIGNMENT.CENTER


def _row_height(row, cm):
    trPr = row._tr.get_or_add_trPr(); h = OxmlElement("w:trHeight")
    h.set(qn("w:val"), str(int(cm * 567))); h.set(qn("w:hRule"), "atLeast"); trPr.append(h)


def _no_borders(table):
    tblPr = table._tbl.tblPr; b = OxmlElement("w:tblBorders")
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        e = OxmlElement(f"w:{side}"); e.set(qn("w:val"), "nil"); b.append(e)
    tblPr.append(b)


def build_kp(rec, items, path, validity_days=30, delivery="5 рабочих дней"):
    """items: [{sku, name, qty, price or None}]"""
    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Cm(21), Cm(29.7)
    sec.left_margin = sec.right_margin = Cm(1.5); sec.top_margin = Cm(1.2); sec.bottom_margin = Cm(1.5)
    st = doc.styles["Normal"]; st.font.name = FONT; st.font.size = Pt(10)
    st.element.rPr.rFonts.set(qn("w:eastAsia"), FONT)

    # Шапка: логотип + реквизиты слева, адресат справа
    head = doc.add_table(rows=1, cols=2); _no_borders(head)
    left, right = head.rows[0].cells
    left.width, right.width = Cm(10), Cm(8)
    lp = left.paragraphs[0]
    logo = os.path.join(ASSETS, "logo.png")
    if os.path.exists(logo):
        lp.add_run().add_picture(logo, width=Cm(5.2))
    else:
        _run(lp, "softline", bold=True, size=24, color=RGBColor(0xB0, 0x1E, 0x2E))
    for line in ["119021, город Москва, ул Льва Толстого, д.", "5 стр. 1, этаж 3, помещ. 1, ком. №2, 2а (а-311)",
                 "Т +7 495 232 00 23 | info@softline.com", "www.softline.ru | www.softline.com"]:
        par = left.add_paragraph(); par.paragraph_format.space_after = Pt(0)
        _run(par, line, size=9, font="Segoe UI Light", color=GREY)
    rp = right.paragraphs[0]; rp.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    rp.paragraph_format.space_before = Pt(18); rp.paragraph_format.space_after = Pt(10)
    _run(rp, f"Куда: {rec.get('customer') or '[Наименование заказчика]'}")
    rp2 = right.add_paragraph(); rp2.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    _run(rp2, f"Исх. № бн от {date.today():%d.%m.%Y}.")

    for _ in range(3):
        _p(doc)
    _p(doc, "Уважаемый заказчик!", align=WD_ALIGN_PARAGRAPH.CENTER, space_after=10)
    _p(doc, "ПАО «Софтлайн» предлагает Вашему вниманию коммерческое предложение на следующих условиях:",
       size=9, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=8)

    # Таблица позиций
    t = doc.add_table(rows=1, cols=6); t.style = "Table Grid"; t.alignment = WD_TABLE_ALIGNMENT.CENTER
    t.autofit = False
    for c, h in zip(t.rows[0].cells, ["Артикул", "Наименование", "Кол-во", "Цена, руб.", "Сумма, руб.", "В т.ч. НДС, руб."]):
        _cell(c, h, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER)
    _row_height(t.rows[0], 1.0)
    total = vat_total = 0; missing = False
    for it in items or [{}]:
        price = it.get("price"); qty = it.get("qty") or 1
        row = t.add_row(); _row_height(row, 1.3); c = row.cells
        _cell(c[0], str(it.get("sku") or ""), align=WD_ALIGN_PARAGRAPH.CENTER, size=7)
        _cell(c[1], it.get("store_name") or it.get("name") or "")
        _cell(c[2], (f"{qty:g}" if isinstance(qty, (int, float)) else str(qty)) if it else "", align=WD_ALIGN_PARAGRAPH.CENTER)
        if price is None:
            missing = True
            for k in (3, 4, 5): _cell(c[k], "")
        else:
            s = price * qty; v = s * VAT / (1 + VAT)
            _cell(c[3], _fmt(price), align=WD_ALIGN_PARAGRAPH.RIGHT); _cell(c[4], _fmt(s), align=WD_ALIGN_PARAGRAPH.RIGHT)
            _cell(c[5], _fmt(v), align=WD_ALIGN_PARAGRAPH.RIGHT); total += s; vat_total += v
    row = t.add_row(); _row_height(row, 1.3); c = row.cells
    _cell(c[0], ""); _cell(c[1], "Итого", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER); _cell(c[2], ""); _cell(c[3], "")
    _cell(c[4], _fmt(total) if total else "", bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT)
    _cell(c[5], _fmt(vat_total) if total else "", bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT)
    for col, w in zip(t.columns, COL_W):
        col.width = w
    for gc, w in zip(t._tbl.tblGrid.findall(qn("w:gridCol")), COL_W):
        gc.set(qn("w:w"), str(int(w.twips if hasattr(w, "twips") else w / 635)))
    for r in t.rows:
        for cell, w in zip(r.cells, COL_W):
            cell.width = w

    pay = (rec.get("payment") or "").lower()
    pay_txt = "Постоплата" if ("пост" in pay or "отсроч" in pay) else "Предоплата" if pay else "[Предоплата/Постоплата]"
    valid = max(validity_days, int(rec.get("kp_validity_days") or 0))
    _p(doc, space_after=6)
    ind = Cm(1.2)
    for line in ["Цена указана с учетом всех налогов, сборов, и других обязательных платежей.",
                 f"Условия оплаты: {pay_txt}.", f"Срок поставки: {delivery}.",
                 f"Срок действия коммерческого предложения - до {date.today() + timedelta(days=valid):%d.%m.%Y}."]:
        _p(doc, line, size=9, indent=ind)

    for _ in range(6):
        _p(doc)
    _p(doc, "Бондаренко Александр", size=9, indent=Cm(0.8))
    _p(doc, "Директор департамента", size=9, indent=Cm(0.8))

    if missing:
        _p(doc)
        _p(doc, "[ЧЕРНОВИК] Для части позиций цена на store.softline.ru не найдена — заполнить вручную. "
                f"Закупка: {rec.get('platform', '')} № {rec.get('purchase_id', '')}.", size=7, indent=Cm(0.8))

    # Нижний колонтитул со слоганом, как в шаблоне
    foot = os.path.join(ASSETS, "footer.png")
    if os.path.exists(foot):
        fp = sec.footer.paragraphs[0]; fp.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fp.add_run().add_picture(foot, width=Cm(14))
    doc.save(path)
    return path
