"""Разведка, шаг 3: формат запроса к mosreg и карточки Фабриканта."""
import os, re, json, sys, html
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.http import S, _proxies


def req(method, url, **kw):
    return S.request(method, url, timeout=25, proxies=_proxies(url), **kw)


API = "https://api.market.mosreg.ru/api/Trade/GetTradesForParticipantOrAnonymous"
H = {"XXX-TenantId-Header": "2", "Origin": "https://market.mosreg.ru", "Referer": "https://market.mosreg.ru/Trade"}
full = {"page": 1, "itemsPerPage": 3, "tradeState": "", "categories": [], "purchaseMethods": [], "classificatorCodes": [],
        "CustomerFullNameOrInn": "", "CustomerAddress": "", "ParticipantHasApplicationsOnTrade": "", "UseCustomerInn": False,
        "UseCustomerAddress": False, "IsImplemented": False, "OnlyTradesWithMyApplications": False, "filterPriceMin": "",
        "filterPriceMax": "", "filterDateFrom": None, "filterDateTo": None, "filterFillingApplicationEndDateFrom": None,
        "filterFillingApplicationEndDateTo": None, "filterTradeEasuzNumber": "", "showOnlyOwnTrades": False,
        "IsSubscribed": False, "sortingParams": []}
print("### mosreg")
for name, body, h in [("полный+tenant", full, H), ("полный", full, {}), ("короткий+tenant", {"page": 1, "itemsPerPage": 3}, H)]:
    try:
        r = req("POST", API, json=body, headers=h)
        print(name, r.status_code, r.text[:1200].replace("\n", " "))
        if r.status_code == 200: break
    except Exception as e:
        print(name, "ОШИБКА", type(e).__name__)
t = req("GET", "https://market.mosreg.ru/Trade").text
for m in re.finditer(r'"(WebApi[A-Za-z]*)"\s*:\s*"https://api\.market\.mosreg\.ru/api/Trade/GetTradesForParticipantOrAnonymous"', t):
    print("ключ настройки:", m.group(1))
print("скрипты:", [s for s in re.findall(r'<script[^>]+src="([^"]+)"', t) if "Trade" in s or "trade" in s][:10])
r = req("GET", "https://api.market.mosreg.ru/api/Common/TradesFilterContent", headers=H)
print("TradesFilterContent:", r.status_code, r.text[:600].replace("\n", " "))

print("\n### fabrikant: карточки")
u = "https://www.fabrikant.ru/procedure/search/purchases?query=программное обеспечение"
t = req("GET", u).text
cards = t.split('data-slot="card"')[1:4]
for c in cards:
    s = html.unescape(re.sub(r"<[^>]+>", " | ", c[:6000]))
    print("---", re.sub(r"(\s*\|\s*)+", " | ", s)[:900])
    print("ссылки:", re.findall(r'href="([^"]+)"', c[:6000])[:4])
for extra in ["&page=2", "&price_to=1000000"]:
    t2 = req("GET", u + extra).text
    print(extra, "первый data-id:", re.findall(r'data-id="(\d+)"', t2)[:3], "было:", re.findall(r'data-id="(\d+)"', t)[:3])
