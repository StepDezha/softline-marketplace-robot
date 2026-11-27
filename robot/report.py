"""Excel-отчёт: чистая таблица с фильтрами, сортировкой по приоритету, без объединённых ячеек."""
import csv
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment
from openpyxl.utils import get_column_letter
from .schema import KEYS, HEADERS

FILL = {"100%": "C6EFCE", "Частично": "FFEB9C", "Не подходит": "F2F2F2"}


def _val(v):
    if isinstance(v, bool):
        return "Да" if v else "Нет"
    return "" if v is None else v


def _sheet(ws, rows):
    ws.append(HEADERS)
    for c in ws[1]:
        c.font = Font(bold=True, color="FFFFFF"); c.fill = PatternFill("solid", fgColor="1F3864")
        c.alignment = Alignment(wrap_text=True, vertical="center")
    for r in rows:
        ws.append([_val(r.get(k)) for k in KEYS])
        fit = r.get("fit")
        if fit in FILL:
            for c in ws[ws.max_row]:
                c.fill = PatternFill("solid", fgColor=FILL[fit])
    ws.freeze_panes = "A2"; ws.auto_filter.ref = ws.dimensions
    widths = {"title": 50, "url": 30, "customer": 30, "risks": 30, "tz_summary": 40, "reject_reason": 30}
    for i, k in enumerate(KEYS, 1):
        ws.column_dimensions[get_column_letter(i)].width = widths.get(k, 16)
    for col in ("nmc", "store_sum", "margin_est"):
        L = get_column_letter(KEYS.index(col) + 1)
        for c in ws[L][1:]:
            c.number_format = "# ##0"


def write_xlsx(rows, path, report_date):
    rows = sorted(rows, key=lambda r: (-(r.get("score") or 0)))
    wb = Workbook()
    ws = wb.active; ws.title = "Подходящие"
    _sheet(ws, [r for r in rows if r.get("fit") != "Не подходит"])
    _sheet(wb.create_sheet("Все найденные"), rows)
    info = wb.create_sheet("Сводка")
    good = [r for r in rows if r.get("fit") == "100%"]
    for line in [
        ("Дата отчёта", report_date), ("Найдено закупок", len(rows)),
        ("Подходят на 100%", len(good)), ("Частично", sum(r.get("fit") == "Частично" for r in rows)),
        ("Сумма НМЦ подходящих, руб.", sum(r.get("nmc") or 0 for r in rows if r.get("fit") != "Не подходит")),
        ("Оценка маржи подходящих, руб.", sum(r.get("margin_est") or 0 for r in rows if r.get("fit") != "Не подходит")),
        ("Примечание", "Маржа — оценка по нормативам вендоров (лист Настройки в Google Таблице)"),
    ]:
        info.append(line)
    info.column_dimensions["A"].width = 32; info.column_dimensions["B"].width = 40
    wb.save(path)
    return path


def write_csv(rows, path):
    with open(path, "w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f, delimiter=";")
        w.writerow(HEADERS)
        for r in rows:
            w.writerow([_val(r.get(k)) for k in KEYS])
    return path
