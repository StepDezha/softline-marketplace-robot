"""Разведка: отвечают ли SberB2B, ЕТП ГПБ, Росэлторг через российский прокси и что отдают."""
import os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.http import S, _proxies

URLS = ["https://sberb2b.ru/", "https://sberb2b.ru/request/supplier/search?q=лицензии",
        "https://etp.gpb.ru/", "https://etpgpb.ru/procedures/?search=программное+обеспечение",
        "https://www.roseltorg.ru/", "https://www.roseltorg.ru/procedures/search?query_field=программное+обеспечение"]
for u in URLS:
    try:
        r = S.get(u, timeout=25, proxies=_proxies(u), allow_redirects=True)
        t = r.text
        title = re.search(r"<title>(.*?)</title>", t, re.S)
        apis = sorted(set(re.findall(r'["\'](https?://[^"\']*api[^"\']*|/api/[^"\' ]{3,80})["\']', t)))[:8]
        links = sorted(set(re.findall(r'href="([^"]*(?:procedure|request|trade|lot|tender)[^"]*)"', t, re.I)))[:6]
        print(f"\n### {u}\n{r.status_code} -> {r.url[:90]} | {len(t)} байт | {(title.group(1).strip()[:80] if title else '-')}")
        print("api:", apis); print("ссылки:", links)
    except Exception as e:
        print(f"\n### {u}\nОШИБКА {type(e).__name__}: {str(e)[:120]}")
