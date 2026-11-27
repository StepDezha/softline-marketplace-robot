"""Стенд: история закупок в браузере, фильтр по дате, выгрузка Excel/CSV за дату или период."""
import io, os, tempfile
from flask import Flask, request, send_file, render_template_string, send_from_directory
from . import db
from .schema import KEYS, HEADERS
from .report import write_xlsx, write_csv

app = Flask(__name__)
OUT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "out"))
PAGE = """<!doctype html><html lang=ru><meta charset=utf-8><meta name=viewport content="width=device-width,initial-scale=1">
<title>Робот маркетплейсов ПО</title>
<style>body{font-family:Arial,sans-serif;margin:16px;color:#1b1b1b}h1{font-size:20px;color:#1F3864}
form{display:flex;flex-wrap:wrap;gap:8px;align-items:end;margin:12px 0}label{font-size:12px;display:flex;flex-direction:column}
.btn{background:#1F3864;color:#fff;padding:7px 12px;border-radius:4px;text-decoration:none;border:0;font-size:13px}
.wrap{overflow-x:auto}table{border-collapse:collapse;font-size:12px;min-width:1100px}th{background:#1F3864;color:#fff;position:sticky;top:0}
td,th{border:1px solid #ccc;padding:4px 6px;vertical-align:top}tr.f100{background:#C6EFCE}tr.fpart{background:#FFEB9C}
.kpi{display:flex;gap:16px;flex-wrap:wrap}.kpi div{background:#f3f5fa;padding:8px 12px;border-radius:6px}</style>
<h1>Робот по работе с маркетплейсами ПО — Softline</h1>
<form><label>Дата прогона<select name=date><option value="">все даты</option>{% for d in dates %}<option {{'selected' if d==sel}}>{{d}}</option>{% endfor %}</select></label>
<label>Соответствие<select name=fit><option value="">все</option>{% for f in ['100%','Частично','Не подходит'] %}<option {{'selected' if f==fit}}>{{f}}</option>{% endfor %}</select></label>
<button class=btn>Показать</button>
<a class=btn href="/export.xlsx?date={{sel}}&fit={{fit}}">Скачать Excel</a><a class=btn href="/export.csv?date={{sel}}&fit={{fit}}">Скачать CSV</a></form>
<div class=kpi><div>Закупок: <b>{{rows|length}}</b></div><div>Подходят на 100%: <b>{{n100}}</b></div><div>Частично: <b>{{npart}}</b></div></div>
<div class=wrap><table><tr>{% for h in headers %}<th>{{h}}</th>{% endfor %}</tr>
{% for r in rows %}<tr class="{{'f100' if r.fit=='100%' else 'fpart' if r.fit=='Частично' else ''}}">{% for k in keys %}<td>
{% if k=='url' and r[k] %}<a href="{{r[k]}}" target=_blank>открыть</a>{% elif k=='kp_file' and r[k] %}<a href="/kp/{{r.run_date or r.found_date}}/{{r[k]}}">КП</a>{% elif r[k] is sameas true %}Да{% elif r[k] is sameas false %}Нет{% else %}{{r[k] if r[k] is not none else ''}}{% endif %}</td>{% endfor %}</tr>{% endfor %}
</table></div><p style="font-size:12px;color:#666">Резерв: ежедневный Excel и CSV приходят на почту, файлы хранятся на сервере в папке out/ и в истории SQLite.</p>"""


def _rows():
    d = request.args.get("date") or None; fit = request.args.get("fit") or None
    rows = db.load(run_date=d)
    if not d:  # без даты — последнее состояние каждой закупки
        latest = {}
        for r in rows:
            latest[(r["platform"], r["purchase_id"])] = r
        rows = list(latest.values())
    if fit:
        rows = [r for r in rows if r.get("fit") == fit]
    return sorted(rows, key=lambda r: -(r.get("score") or 0)), d, fit


@app.route("/")
def index():
    rows, d, fit = _rows()
    return render_template_string(PAGE, rows=rows, dates=db.dates(), sel=d or "", fit=fit or "", keys=KEYS, headers=HEADERS,
                                  n100=sum(r.get("fit") == "100%" for r in rows), npart=sum(r.get("fit") == "Частично" for r in rows))


@app.route("/export.<fmt>")
def export(fmt):
    rows, d, _ = _rows(); tag = d or "все_даты"
    tmp = tempfile.mkdtemp()
    p = write_xlsx(rows, os.path.join(tmp, f"закупки_{tag}.xlsx"), tag) if fmt == "xlsx" else write_csv(rows, os.path.join(tmp, f"закупки_{tag}.csv"))
    return send_file(p, as_attachment=True, download_name=os.path.basename(p))


@app.route("/kp/<day>/<name>")
def kp(day, name):
    for d in [day] + db.dates():
        if os.path.exists(os.path.join(OUT, d, name)):
            return send_from_directory(os.path.join(OUT, d), name, as_attachment=True)
    return "Файл не найден", 404


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", "8080")))
