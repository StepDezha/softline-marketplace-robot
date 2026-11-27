"""Разведка российских площадок через RU_PROXY: печатает коротко, что отдаёт каждый адрес.
Запуск на сервере: set -a; . ./.env; set +a; python3 tools/probe.py"""
import os, re, json, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from robot.http import S, _proxies

Q = "программное обеспечение"


def show(method, url, **kw):
    try:
        r = S.request(method, url, timeout=25, proxies=_proxies(url), **kw)
    except Exception as e:
        print(f"\n### {method} {url}\nОШИБКА {type(e).__name__}"); return
    t = r.text
    print(f"\n### {method} {url}\n{r.status_code} {r.headers.get('content-type','')} {len(t)} байт")
    if "json" in r.headers.get("content-type", ""):
        try:
            d = r.json()
            if isinstance(d, dict):
                print("ключи:", list(d)[:20])
                for k, v in d.items():
                    if isinstance(v, list) and v:
                        print(f"{k}[0]:", json.dumps(v[0], ensure_ascii=False)[:1500]); break
            else:
                print(json.dumps(d, ensure_ascii=False)[:1500])
        except Exception:
            print(t[:800])
        return
    title = re.search(r"<title>(.*?)</title>", t, re.S)
    print("title:", (title.group(1).strip()[:120] if title else "-"))
    links = sorted(set(re.findall(r'href="([^"]*(?:procedure|trade|purchase|lot)[^"]*)"', t, re.I)))[:12]
    print("ссылки:", links)
    apis = sorted(set(re.findall(r'["\'](https?://[^"\']*api[^"\']*|/api/[^"\' ]*)["\']', t)))[:15]
    print("api:", apis)
    if len(t) < 3000:
        print(t[:1500])


show("POST", "https://api.market.mosreg.ru/api/Trade/GetTradesForParticipantOrAnonymous",
     json={"page": 1, "itemsPerPage": 3, "tradeState": 1, "filterTradeEasuz": True, "Name": Q})
show("GET", "https://market.mosreg.ru/Trade")
show("GET", f"https://www.fabrikant.ru/procedure/search/purchases?query={Q}")
show("GET", f"https://www.fabrikant.ru/trades/procedure/search/?query={Q}")
show("GET", "https://market.rts-tender.ru/")
