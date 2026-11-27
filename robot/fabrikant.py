"""Фабрикант (fabrikant.ru): страница поиска закупок отдаёт карточки в HTML (Next.js), разбираем их.
Площадка режет зарубежные IP — запросы идут через RU_PROXY. Ссылка ведёт на карточку закупки на площадке."""
import re, html
from datetime import datetime
from urllib.parse import quote
from .http import get
from .scoring import is_software, detect_vendors

SEARCH = "https://www.fabrikant.ru/procedure/search/purchases?query={q}&price_to=1000000"
QUERIES = ["программное обеспечение", "лицензии", "неисключительные права", "антивирус", "Касперский",
           "Астра Линукс", "КриптоПро", "Dr.Web", "РЕД ОС", "МойОфис", "1С", "подписка"]
COMPETITIVE_TYPES = ("аукцион", "конкурс", "котиров")


def _tokens(card):
    card = re.sub(r"</?(?:mark|em|b|strong|i)\b[^>]*>", "", card)  # подсветка слов запроса режет заголовок
    txt = html.unescape(re.sub(r"<[^>]+>", "\n", card))
    return [t.strip() for t in txt.split("\n") if t.strip()]


def _after(tok, label):
    try:
        return tok[tok.index(label) + 1]
    except (ValueError, IndexError):
        return ""


def parse_card(card):
    tok = _tokens(card)
    if "Организатор" not in tok:
        return None
    joined = " | ".join(tok)
    ptype = tok[tok.index("№") - 1] if "№" in tok[1:] else tok[0]
    org = tok.index("Организатор")
    sec = max((i for i, t in enumerate(tok[:org]) if re.search(r"ФЗ|[Зз]акупки|оммерческ", t)), default=org - 2)
    title = re.sub(r"\s+", " ", " ".join(tok[sec + 1:org])).strip() or tok[org - 1]
    links = [h for h in re.findall(r'href="([^"]+)"', card) if "/procedure/" in h and "search" not in h]
    pid = re.search(r"№ \| (\d+)", joined)
    oos = re.search(r"\b(\d{19}|\d{11})\b", joined)
    dl = re.search(r"Дата окончания при[её]ма заявок \| (\d{2})\.(\d{2})\.(\d{4})", joined)
    price = re.search(r"(\d{1,3}(?:[ \u00a0]\d{3})*)(?:\s*\|?\s*,\s*\|?\s*(\d{2}))?\s*\|?\s*(?:RUB|₽|руб)", joined)
    nmc = float(re.sub(r"\D", "", price.group(1)) + "." + (price.group(2) or "00")) if price else None
    status = next((t for t in tok if t in ("Прием заявок", "Приём заявок", "Не состоялась", "Завершена", "Отменена")), "")
    return {
        "platform": "Фабрикант", "purchase_id": (oos.group(1) if oos else (pid.group(1) if pid else "")),
        "url": links[0] if links else "https://www.fabrikant.ru/procedure/search/purchases",
        "title": title, "description": f"{title}\nСпособ: {ptype}. Раздел: {_after(tok, status) if status else ''}.",
        "files": [], "deadline": f"{dl.group(3)}-{dl.group(2)}-{dl.group(1)}" if dl else "", "tags": [ptype],
        "items": [{"name": title, "qty": 1, "start_price": nmc}], "nmc": nmc,
        "customer": _after(tok, "Заказчик") or _after(tok, "Организатор"),
        "smb_only": "МСП" in tok, "competitive": any(w in ptype.lower() for w in COMPETITIVE_TYPES),
        "_status": status,
    }


def collect(queries=QUERIES):
    out, seen = [], set()
    for q in queries:
        try:
            t = get(SEARCH.format(q=quote(q)), tries=2).text
        except Exception as e:
            print(f"Фабрикант «{q}»: ошибка {e}", flush=True); continue
        cards = [p for p in re.split(r'(?=<div[^>]*data-id="\d+")', t) if re.match(r'<div[^>]*data-id="\d+"', p)]
        n = 0
        for c in cards:
            r = parse_card(c[:20000])
            if not r or r["purchase_id"] in seen or r.pop("_status") not in ("Прием заявок", "Приём заявок"):
                continue
            if not (is_software(r["title"]) or detect_vendors(r["title"])):
                continue
            seen.add(r["purchase_id"]); out.append(r); n += 1
        print(f"Фабрикант «{q}»: карточек {len(cards)}, отобрано {n}", flush=True)
    return out
