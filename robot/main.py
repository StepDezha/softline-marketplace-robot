"""Ежедневный запуск: сбор -> извлечение условий -> цены store.softline.ru -> скоринг -> КП -> история -> отчёт -> почта.
Запуск: python -m robot.main [--input закупки.json] [--no-mail]"""
import argparse, json, os, re, html, threading
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from . import bidzaar, mosreg, fabrikant, store, db, llm
from .extract import extract
from .scoring import qualify
from .kp import build_kp
from .report import write_xlsx, write_csv

OUT = os.path.join(os.path.dirname(__file__), "..", "out")
MAX_PRICED_ITEMS = 15   # больше позиций не ищем в каталоге: КП на длинный список всё равно собирается вручную
WORKERS = 6


def enrich_prices(r):
    total, found = 0, 0
    for it in (r.get("items") or [])[:MAX_PRICED_ITEMS]:
        if not it.get("name"):
            continue
        try:
            m = store.best_sku(it["name"], it.get("qty") or 1, query=it.get("search_query"))
        except Exception:
            m = None
        if m:
            it.update(sku=m.get("sku", ""), store_name=m.get("name"), price=m.get("price"), store_url=m.get("url"))
            if m.get("price"):
                total += m["price"] * (it.get("qty") or 1); found += 1
        else:
            it.setdefault("price", None)
    r["store_sum"] = round(total) if total else None
    r["all_items_found"] = bool(r.get("items")) and found == len(r["items"])


def collect_all():
    """Все площадки; упавшая площадка не останавливает прогон (резерв: остальные источники и история)."""
    recs = []
    sources = [("Bidzaar", bidzaar.collect)]
    if os.environ.get("RU_PROXY"):
        sources += [("market.mosreg", mosreg.collect), ("Фабрикант", fabrikant.collect)]
    for name, fn in sources:
        try:
            recs += fn()
        except Exception as e:
            print(f"{name} недоступна, пропускаю: {e}", flush=True)
    return recs


def run(input_json=None, mail=True, today=None):
    today = today or date.today(); stamp = today.isoformat()
    out = os.path.join(OUT, stamp); os.makedirs(out, exist_ok=True)
    recs = json.load(open(input_json, encoding="utf-8")) if input_json else collect_all()
    usage = {"calls": 0, "input_tokens": 0, "output_tokens": 0}
    print(f"Найдено закупок: {len(recs)}. Разбираю условия и ищу цены...", flush=True)
    lock = threading.Lock(); done = [0]

    def process(r):
        extract(r)
        if llm.available() and "срок приёма КП истёк" not in qualify(dict(r), today)["reject_reason"]:
            try:
                u = llm.analyze(r)
                if u:
                    with lock:
                        usage["calls"] += 1; usage["input_tokens"] += u["input_tokens"]; usage["output_tokens"] += u["output_tokens"]
            except Exception as e:
                print("LLM недоступна, работаю по правилам:", e, flush=True)
        if r.get("items"):
            pre = qualify(dict(r), today)  # предварительный отсев, чтобы не искать цены для «не ПО»
            if pre["fit"] != "Не подходит" or "сумма" in pre["reject_reason"]:
                enrich_prices(r)
        qualify(r, today)
        if r["fit"] == "100%":
            safe = re.sub(r"[^\w-]", "_", f"{r['platform']}_{r['purchase_id']}")
            r["kp_file"] = os.path.basename(build_kp(r, r.get("items") or [], os.path.join(out, f"КП_{safe}.docx")))
        with lock:
            done[0] += 1
            print(f"[{done[0]}/{len(recs)}] {r.get('platform')} {r.get('purchase_id')}: {(r.get('title') or '')[:60]} -> {r['fit']}", flush=True)

    def safe_process(r):
        try:
            process(r)
        except Exception as e:  # одна сбойная закупка не роняет прогон
            print("ошибка разбора", r.get("purchase_id"), e, flush=True)
            r.setdefault("fit", "Не подходит"); r.setdefault("score", 0); r.setdefault("reject_reason", f"ошибка разбора: {e}")

    with ThreadPoolExecutor(WORKERS) as ex:
        list(ex.map(safe_process, recs))
    db.save(recs, stamp)
    json.dump({"date": stamp, "procurements": len(recs), **usage}, open(os.path.join(out, "usage.json"), "w"))
    xlsx = write_xlsx(recs, os.path.join(out, f"Отчёт_закупки_{stamp}.xlsx"), stamp)
    csvp = write_csv(recs, os.path.join(out, f"закупки_{stamp}.csv"))
    if mail and (os.environ.get("SMTP_USER") or os.environ.get("MAIL_WEBHOOK")):
        from .mailer import send
        good = sorted([r for r in recs if r["fit"] != "Не подходит"], key=lambda r: -r["score"])
        rows = "".join(f"<tr><td>{r['score']}</td><td>{r['fit']}</td><td><a href='{r['url']}'>{html.escape(r['title'] or '')}</a></td>"
                       f"<td>{html.escape(r.get('customer') or '')}</td><td>{r.get('deadline','')}</td><td>{html.escape(r.get('risks') or '')}</td></tr>"
                       for r in good[:15])
        body = (f"<p>Робот маркетплейсов ПО, отчёт за {today:%d.%m.%Y}.</p><p>Найдено: {len(recs)}, подходят: {len(good)}, "
                f"КП подготовлено: {sum(1 for r in recs if r.get('kp_file'))}.</p>"
                f"<table border=1 cellpadding=4><tr><th>Приоритет</th><th>Соответствие</th><th>Закупка</th><th>Заказчик</th><th>Срок КП</th><th>Риски</th></tr>{rows}</table>"
                f"<p>Полный отчёт и КП во вложении. Стенд: {os.environ.get('STAND_URL','')}</p>")
        kps = [os.path.join(out, r["kp_file"]) for r in recs if r.get("kp_file")]
        send(f"Закупки ПО: отчёт за {today:%d.%m.%Y}", body, [xlsx, csvp] + kps)
    good = [r for r in recs if r["fit"] != "Не подходит"]
    print(f"Готово: {len(recs)} закупок, подходят {len(good)}, КП: {sum(1 for r in recs if r.get('kp_file'))}. Отчёт: {xlsx}", flush=True)
    return recs


if __name__ == "__main__":
    a = argparse.ArgumentParser(); a.add_argument("--input"); a.add_argument("--no-mail", action="store_true")
    x = a.parse_args(); run(x.input, mail=not x.no_mail)
