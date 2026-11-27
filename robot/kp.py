"""КП по шаблону ПАО «Софтлайн» (Word). Пустая цена = позиции нет цены на store.softline.ru."""
from datetime import date, timedelta
from docx import Document
from docx.shared import Pt, Cm
from docx.enum.text import WD_ALIGN_PARAGRAPH

VAT = 0.20  # ПО из реестра отечественного ПО часто без НДС — менеджер проверяет


def _p(doc, text="", bold=False, size=10, align=None):
    par = doc.add_paragraph()
    r = par.add_run(text); r.bold = bold; r.font.size = Pt(size)
    if align: par.alignment = align
    return par


def build_kp(rec, items, path, validity_days=30, delivery="5 рабочих дней"):
    """items: [{sku, name, qty, price or None}]"""
    doc = Document()
    for s in doc.sections:
        s.left_margin = s.right_margin = Cm(2); s.top_margin = Cm(1.5)
    st = doc.styles["Normal"]; st.font.name = "Arial"; st.font.size = Pt(10)

    _p(doc, f"Куда: {rec.get('customer') or '[Наименование заказчика]'}", align=WD_ALIGN_PARAGRAPH.RIGHT)
    _p(doc, f"Исх. № бн от {date.today():%d.%m.%Y}", align=WD_ALIGN_PARAGRAPH.RIGHT)
    _p(doc, "ПАО «Софтлайн»\n119021, город Москва, ул Льва Толстого, д. 5 стр. 1, этаж 3, помещ. 1, ком. №2, 2а (а-311)\n"
            "Т +7 495 232 00 23 | info@softline.com\nwww.softline.ru | www.softline.com", size=8)
    _p(doc, "Уважаемый заказчик!", bold=True, size=12, align=WD_ALIGN_PARAGRAPH.CENTER)
    _p(doc, "ПАО «Софтлайн» предлагает Вашему вниманию коммерческое предложение на следующих условиях:")
    _p(doc, f"Закупка: {rec.get('platform','')} № {rec.get('purchase_id','')} — {rec.get('title','')}", size=8)

    t = doc.add_table(rows=1, cols=6); t.style = "Table Grid"
    for c, h in zip(t.rows[0].cells, ["Артикул", "Наименование", "Кол-во", "Цена, руб.", "Сумма, руб.", "В т.ч. НДС, руб."]):
        c.text = h; c.paragraphs[0].runs[0].bold = True
    total = vat_total = 0; missing = False
    for it in items:
        price = it.get("price"); qty = it.get("qty") or 1
        row = t.add_row().cells
        row[0].text = str(it.get("sku") or ""); row[1].text = it.get("name", ""); row[2].text = str(qty)
        if price is None:
            missing = True
        else:
            s = price * qty; v = s * VAT / (1 + VAT)
            row[3].text = f"{price:,.2f}".replace(",", " "); row[4].text = f"{s:,.2f}".replace(",", " ")
            row[5].text = f"{v:,.2f}".replace(",", " "); total += s; vat_total += v
    row = t.add_row().cells
    row[1].text = "Итого"; row[1].paragraphs[0].runs[0].bold = True
    row[4].text = f"{total:,.2f}".replace(",", " ") if total else ""
    row[5].text = f"{vat_total:,.2f}".replace(",", " ") if total else ""

    pay = (rec.get("payment") or "").lower()
    pay_txt = "Постоплата" if ("пост" in pay or "отсроч" in pay) else "Предоплата" if pay else "[Предоплата/Постоплата]"
    valid = max(validity_days, int(rec.get("kp_validity_days") or 0))
    _p(doc, "")
    _p(doc, "Цена указана с учетом всех налогов, сборов, и других обязательных платежей.")
    _p(doc, f"Условия оплаты: {pay_txt}.")
    _p(doc, f"Срок поставки: {delivery}.")
    _p(doc, f"Срок действия коммерческого предложения - до {date.today() + timedelta(days=valid):%d.%m.%Y}.")
    _p(doc, "\nБондаренко Александр\nДиректор департамента")
    if missing:
        _p(doc, "\n[ЧЕРНОВИК] Для части позиций цена на store.softline.ru не найдена — заполнить вручную.", bold=True, size=8)
    doc.save(path)
    return path
