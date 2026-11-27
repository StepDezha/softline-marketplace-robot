"""Электронный магазин Московской области (market.mosreg.ru): открытый JSON-API списка закупок.
Площадка режет зарубежные IP, поэтому запросы идут через RU_PROXY (российский сервер).
Это закупки малого объёма без конкурсной процедуры; флаг IsSmp = закупка только для МСП."""
import time
from datetime import datetime, timedelta, timezone
from .http import S, _proxies
from .scoring import is_software, detect_vendors

API = "https://api.market.mosreg.ru/api"
H = {"XXX-TenantId-Header": "2", "Origin": "https://market.mosreg.ru", "Referer": "https://market.mosreg.ru/Trade"}
PAGE = 200
MAX_PAGES = 40      # ~8 000 свежих закупок за прогон
DAYS_BACK = 7       # берём опубликованные за последнюю неделю
ACCEPTING = 15      # статус «Приём предложений»


def _page(n):
    body = {"page": n, "itemsPerPage": PAGE, "tradeState": "", "categories": [], "purchaseMethods": [],
            "classificatorCodes": [], "CustomerFullNameOrInn": "", "CustomerAddress": "",
            "ParticipantHasApplicationsOnTrade": "", "UseCustomerInn": False, "UseCustomerAddress": False,
            "IsImplemented": False, "OnlyTradesWithMyApplications": False, "filterPriceMin": "",
            "filterPriceMax": "", "filterDateFrom": None, "filterDateTo": None,
            "filterFillingApplicationEndDateFrom": None, "filterFillingApplicationEndDateTo": None,
            "filterTradeEasuzNumber": "", "showOnlyOwnTrades": False, "IsSubscribed": False, "sortingParams": []}
    url = f"{API}/Trade/GetTradesForParticipantOrAnonymous"
    for i in range(3):
        try:
            r = S.post(url, json=body, headers=H, timeout=40, proxies=_proxies(url))
            if r.status_code == 200:
                return r.json().get("invdata") or []
        except Exception:
            pass
        time.sleep(2 * (i + 1))
    raise RuntimeError(f"mosreg: не удалось загрузить страницу {n}")


def _rec(t):
    title = t.get("TradeName") or ""
    price = t.get("InitialPrice") if t.get("IsInitialPriceDefined") else None
    return {
        "platform": "market.mosreg", "purchase_id": str(t.get("Id")),
        "url": f"https://market.mosreg.ru/Trade/ViewTrade/{t.get('Id')}",
        "title": title, "description": f"{title}\nКатегория: {t.get('CategoryName') or ''}. Источник: {t.get('SourcePlatformName') or ''}.",
        "files": [], "deadline": (t.get("FillingApplicationEndDate") or "")[:10], "tags": [],
        "items": [{"name": title, "qty": 1, "start_price": price}],
        "nmc": price, "customer": t.get("CustomerFullName"),
        "smb_only": bool(t.get("IsSmp")), "competitive": False,
    }


def collect():
    since = datetime.now(timezone.utc) - timedelta(days=DAYS_BACK)
    out, seen, total = [], set(), 0
    for n in range(1, MAX_PAGES + 1):
        rows = _page(n)
        if not rows:
            break
        total += len(rows); oldest = None
        for t in rows:
            pub = (t.get("PublicationDate") or "")[:19]
            oldest = pub if (oldest is None or pub < oldest) else oldest
            if t.get("TradeState") != ACCEPTING or t.get("Id") in seen:
                continue
            if (t.get("InitialPrice") or 0) > 1_000_000:
                continue
            name = t.get("TradeName") or ""
            if not (is_software(name) or detect_vendors(name)):
                continue
            seen.add(t.get("Id")); out.append(_rec(t))
        if oldest and oldest < since.strftime("%Y-%m-%dT%H:%M:%S"):
            break
    print(f"market.mosreg: просмотрено {total} закупок, по ПО отобрано {len(out)}", flush=True)
    return out
