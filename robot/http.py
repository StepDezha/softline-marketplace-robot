import os, requests, time
from urllib.parse import urlparse
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
      "Accept-Language": "ru-RU,ru;q=0.9"}
S = requests.Session(); S.headers.update(UA)


# Российские площадки не пускают зарубежные IP: запросы к ним идут через прокси на российском сервере.
# RU_PROXY=http://user:pass@IP:3128 в .env; Bidzaar и store.softline.ru ходят напрямую.
RU_PROXY = os.environ.get("RU_PROXY")
DIRECT = ("bidzaar.com", "store.softline.ru")


def _proxies(url):
    host = urlparse(url).hostname or ""
    if RU_PROXY and not host.endswith(DIRECT):
        return {"http": RU_PROXY, "https": RU_PROXY}
    return None


def get(url, tries=3, timeout=30, **kw):
    kw.setdefault("proxies", _proxies(url))
    for i in range(tries):
        try:
            r = S.get(url, timeout=timeout, **kw)
            if r.status_code == 200:
                return r
            if 400 <= r.status_code < 500 and r.status_code != 429:
                break  # нет доступа к странице — повторять бессмысленно
        except requests.RequestException:
            pass
        if i < tries - 1:
            time.sleep(2 * (i + 1))
    raise RuntimeError(f"не удалось загрузить {url}")
