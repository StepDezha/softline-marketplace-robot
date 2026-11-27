"""Bidzaar: открытый JSON-API публичных закупок (без логина)."""
import re, html
from urllib.parse import quote
from .http import get

BASE = "https://bidzaar.com"
QUERIES = ["лиценз", "программн", "неисключительн", "антивирус", "Касперск", "Astra", "Астра", "КриптоПро",
           "Dr.Web", "UserGate", "РЕД ОС", "Базальт", "Positive", "MaxPatrol", "Киберпротект", "подписк", "ПО "]


def _list(q, size=50):
    u = (f"{BASE}/api/process/light/procedures/available?paging.page=1&paging.size={size}"
         "&sorting.key=publishDate&sorting.direction=desc&logic=and"
         "&filters%5B0%5D.operator=in&filters%5B0%5D.field=status&filters%5B0%5D.value=%5B1%5D"
         f"&filters%5B1%5D.operator=contains&filters%5B1%5D.field=name&filters%5B1%5D.value={quote(q)}")
    return get(u).json().get("items", [])


def _text(h):
    h = re.sub(r"<(br|/p|/li)[^>]*>", "\n", h or "")
    return html.unescape(re.sub(r"<[^>]+>", "", h)).strip()


def detail(pid):
    mv = get(f"{BASE}/api/process/light/procedures/read/{pid}/main-view").json()
    ver = (mv.get("versionInformation") or {}).get("id")
    try:
        pos = get(f"{BASE}/api/process/light/procedures/read/{pid}/versions/{ver}/positions").json() if ver else []
    except Exception:
        pos = []  # позиции закрыты для анонимного просмотра — разберём по описанию
    gi = mv.get("generalInformation", {}); par = mv.get("parameters", {})
    files = [f"{f.get('name')}.{f.get('extension')}" for f in gi.get("files") or []]
    nmc = sum((p.get("startPrice") or 0) * (p.get("count") or 1) for p in pos or []) or None
    return {
        "platform": "Bidzaar", "purchase_id": gi.get("number"), "url": f"{BASE}/app/process/light/{pid}",
        "title": gi.get("name"), "description": _text(gi.get("description")), "files": files,
        "deadline": (par.get("acceptanceEndDate") or "")[:10], "tags": mv.get("tags") or [],
        "items": [{"name": p.get("name"), "qty": p.get("count") or 1, "unit": p.get("unit"), "start_price": p.get("startPrice")}
                  for p in pos or []],
        "nmc": nmc, "company_id": gi.get("companyId"),
    }


def collect(queries=QUERIES):
    seen, out = set(), []
    for q in queries:
        items = _list(q)
        print(f"Bidzaar «{q}»: {len(items)} закупок", flush=True)
        for it in items:
            if it["id"] in seen:
                continue
            seen.add(it["id"])
            try:
                d = detail(it["id"])
            except Exception as e:
                print("пропускаю закупку", it.get("number"), e)
                continue
            d["customer"] = it.get("companyName")
            out.append(d)
    return out
