"""Ежедневный прогон: закупки (JSON от сборщика) -> квалификация -> цены -> КП -> Excel/CSV."""
import json, os, re, sys
from datetime import date
from .scoring import qualify
from .kp import build_kp
from .report import write_xlsx, write_csv


def run(input_json, out_dir, today=None, price_lookup=None):
    today = today or date.today()
    recs = json.load(open(input_json, encoding="utf-8"))
    os.makedirs(out_dir, exist_ok=True)
    for r in recs:
        r.setdefault("found_date", today.isoformat())
        items = r.get("items") or []
        if price_lookup:
            for it in items:
                it["price"] = price_lookup(it["name"])  # None, если на сайте нет цены
        prices = [it.get("price") for it in items]
        r["store_sum"] = sum((p or 0) * (it.get("qty") or 1) for p, it in zip(prices, items)) or None
        qualify(r, today)
        if r["fit"] == "100%":
            safe = re.sub(r"[^\w-]", "_", f"{r.get('platform','')}_{r.get('purchase_id','')}")
            r["kp_file"] = os.path.basename(build_kp(r, items, os.path.join(out_dir, f"КП_{safe}.docx")))
    stamp = today.isoformat()
    write_xlsx(recs, os.path.join(out_dir, f"Отчёт_закупки_{stamp}.xlsx"), stamp)
    write_csv(recs, os.path.join(out_dir, f"закупки_{stamp}.csv"))
    return recs


if __name__ == "__main__":
    run(sys.argv[1], sys.argv[2])
