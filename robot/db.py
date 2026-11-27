"""История закупок в SQLite: каждая закупка хранится по дням (снимок на дату прогона)."""
import json, sqlite3, os
from .schema import KEYS

DB = os.environ.get("ROBOT_DB", os.path.join(os.path.dirname(__file__), "..", "data", "history.sqlite"))


def conn():
    os.makedirs(os.path.dirname(DB), exist_ok=True)
    c = sqlite3.connect(DB)
    c.execute("""CREATE TABLE IF NOT EXISTS snapshots(
        run_date TEXT, platform TEXT, purchase_id TEXT, first_seen TEXT, data TEXT,
        PRIMARY KEY(run_date, platform, purchase_id))""")
    return c


def save(recs, run_date):
    c = conn()
    for r in recs:
        first = c.execute("SELECT MIN(first_seen) FROM snapshots WHERE platform=? AND purchase_id=?",
                          (r["platform"], r["purchase_id"])).fetchone()[0] or run_date
        r["found_date"] = first
        row = {k: r.get(k) for k in KEYS}; row["run_date"] = run_date
        c.execute("INSERT OR REPLACE INTO snapshots VALUES(?,?,?,?,?)",
                  (run_date, r["platform"], r["purchase_id"], first, json.dumps(row, ensure_ascii=False, default=str)))
    c.commit(); c.close()


def dates():
    c = conn(); d = [x[0] for x in c.execute("SELECT DISTINCT run_date FROM snapshots ORDER BY run_date DESC")]; c.close()
    return d


def load(run_date=None, date_from=None, date_to=None):
    c = conn(); q = "SELECT data FROM snapshots WHERE 1=1"; a = []
    if run_date:
        q += " AND run_date=?"; a.append(run_date)
    if date_from:
        q += " AND run_date>=?"; a.append(date_from)
    if date_to:
        q += " AND run_date<=?"; a.append(date_to)
    rows = [json.loads(x[0]) for x in c.execute(q, a)]; c.close()
    return rows
