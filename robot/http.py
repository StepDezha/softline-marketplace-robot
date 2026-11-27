import requests, time
UA = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/130 Safari/537.36",
      "Accept-Language": "ru-RU,ru;q=0.9"}
S = requests.Session(); S.headers.update(UA)


def get(url, tries=3, timeout=30, **kw):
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
