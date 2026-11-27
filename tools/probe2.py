"""Разведка, шаг 2: эндпоинты Trade на market.mosreg и устройство страницы поиска Фабриканта."""
import os, re, json, sys, html
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.http import S, _proxies


def req(method, url, **kw):
    return S.request(method, url, timeout=25, proxies=_proxies(url), **kw)


print("### mosreg: эндпоинты Trade")
t = req("GET", "https://market.mosreg.ru/Trade").text
print(sorted(set(u for u in re.findall(r'https://api\.market\.mosreg\.ru/api/[A-Za-z/]+', t) if "Trade" in u))[:40])
for m in re.finditer(r'GetTrades[A-Za-z]*', t):
    print("контекст:", re.sub(r"\s+", " ", t[max(0, m.start()-300):m.end()+500])[:800]); break
r = req("POST", "https://api.market.mosreg.ru/api/Trade/GetTradesForParticipantOrAnonymous",
        json={"page": 1, "itemsPerPage": 3})
print("POST минимальный:", r.status_code, r.text[:300])

print("\n### fabrikant")
t = req("GET", "https://www.fabrikant.ru/procedure/search/purchases?query=программное обеспечение").text
print("__NEXT_DATA__:", "__NEXT_DATA__" in t, "| __next_f:", t.count("__next_f.push"))
i = t.find("44.fabrikant.ru/44/procedure")
txt = re.sub(r"<[^>]+>", " | ", t[max(0, i-3000):i+2500])
print("текст вокруг первой закупки:", re.sub(r"(\s*\|\s*)+", " | ", html.unescape(txt))[:2500])
print("все домены ссылок:", sorted(set(re.findall(r'href="https?://([^/"]+)', t))))
print("примеры ссылок не-44:", sorted(set(re.findall(r'href="(https?://[^"]*procedure[^"]*)"', t)) - set(re.findall(r'href="(https://44[^"]*)"', t)))[:10])
print("пагинация:", sorted(set(re.findall(r'[?&](page|offset|limit|per_page)=\d+', t))))
