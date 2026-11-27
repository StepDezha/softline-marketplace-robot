"""Каталог store.softline.ru: поиск товара и точные цены по артикулам (familyFilteredProducts на странице семейства)."""
import json, re, html
from functools import lru_cache
from difflib import SequenceMatcher
from .http import get

BASE = "https://store.softline.ru"


def search(query, limit=5):
    """Семейства товаров из поиска: [{name, brand, url, price_from}]"""
    return [dict(x) for x in _search(query.strip().lower()[:120], limit)]


@lru_cache(maxsize=2000)
def _search(query, limit):
    t = get(f"{BASE}/search/", params={"query": query}, tries=2, timeout=15).text
    out = []
    for m in re.finditer(r'data-ecommerce="([^"]+)"(.*?)b-product-item__current-price[^>]*>(.*?)</', t, re.S):
        data = json.loads(html.unescape(m.group(1)))
        href = re.search(r'href="(/[^"?]+/)', m.group(2))
        price = re.sub(r"[^\d,]", "", m.group(3)).replace(",", ".")
        out.append({"name": data.get("item_name"), "brand": data.get("item_brand"),
                    "category": data.get("item_category2"), "url": BASE + href.group(1) if href else None,
                    "price_from": float(price) if price else None})
        if len(out) >= limit:
            break
    return tuple(tuple(sorted(o.items())) for o in out)


def _json_array_after(text, key):
    i = text.find(f'"{key}"')
    if i < 0:
        return []
    j = text.find("[", i); depth = 0
    for k in range(j, len(text)):
        if text[k] == "[": depth += 1
        elif text[k] == "]":
            depth -= 1
            if depth == 0:
                return json.loads(text[j:k + 1])
    return []


@lru_cache(maxsize=2000)
def _family_page(url):
    return get(url, tries=2, timeout=15).text


def family_skus(url):
    """Все артикулы семейства: [{sku, name, price, vat, min_qty, max_qty, config}]"""
    t = _family_page(url)
    return [{"sku": p["sku"], "name": p["name"], "price": float(p["priceWithDiscount"]) if p.get("priceWithDiscount") else None,
             "vat": p.get("vat"), "min_qty": p.get("minQuantity"), "max_qty": p.get("maxQuantity"),
             "config": p.get("shortConfiguration") or "", "url": url}
            for p in _json_array_after(t, "familyFilteredProducts")]


def _sim(a, b):
    return SequenceMatcher(None, a.lower(), b.lower()).ratio()


def best_sku(position_name, qty=1, query=None):
    """Подбор артикула под позицию закупки. Возвращает dict или None (цены нет — поле КП пустое)."""
    fams = search(query or position_name)
    if not fams:
        return None
    fam = max(fams, key=lambda f: _sim(position_name, f["name"] or ""))
    skus = family_skus(fam["url"]) if fam.get("url") else []
    fit = [s for s in skus if (s["min_qty"] or 0) <= qty <= (s["max_qty"] or 10**9)] or skus
    want_renew = "продлен" in position_name.lower() or "renewal" in position_name.lower()
    fit = [s for s in fit if ("продлен" in s["name"].lower()) == want_renew] or fit
    m = re.search(r"(\d)\s*(?:year|год|года|лет)", position_name.lower())
    if m:
        fit = [s for s in fit if f"{m.group(1)} год" in s["name"] or f"{int(m.group(1))*12} мес" in s["config"]] or fit
    if not fit:
        return {"sku": "", "name": fam["name"], "price": None, "url": fam["url"], "match": "семейство"}
    s = max(fit, key=lambda s: _sim(position_name, s["name"] + " " + s["config"]))
    return {**s, "match": "артикул"}
