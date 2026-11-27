"""Разведка Фабриканта: текст карточек закупок и параметры фильтров поиска."""
import os, re, sys, html
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.http import S, _proxies

u = "https://www.fabrikant.ru/procedure/search/purchases?query=программное обеспечение&price_to=1000000"
t = S.get(u, timeout=30, proxies=_proxies(u)).text
parts = re.split(r'(?=<div[^>]*data-id="\d+")', t)
cards = [p for p in parts if re.match(r'<div[^>]*data-id="\d+"', p)]
print("карточек:", len(cards))
for c in cards[:3]:
    txt = html.unescape(re.sub(r"<[^>]+>", " | ", c[:15000]))
    print("---", re.sub(r"(\s*\|\s*)+", " | ", txt)[:1300])
    print("ссылки:", [h for h in re.findall(r'href="([^"]+)"', c[:15000]) if "procedure" in h or "trade" in h][:4])
print("\nпараметры фильтров:", sorted(set(re.findall(r'(?:\?|&|\\u0026)([a-z_\[\]]+)=', t)))[:60])
