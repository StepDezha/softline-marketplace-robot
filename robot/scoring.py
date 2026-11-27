"""Квалификация и приоритизация закупок по критериям заказчика."""
import re
from datetime import date, datetime
from . import config as C


def _low(*parts):
    return " ".join(str(p or "") for p in parts).lower()


def detect_vendors(text):
    # ключ ищется с начала слова (АльфаСтрахование ≠ Астра); «$» в конце — целое слово (Астрахань ≠ Астра)
    t = " " + text.lower()
    def hit(k):
        whole = k.endswith("$"); k = k.rstrip("$")
        return re.search(r"(?<![а-яёa-z])" + re.escape(k) + (r"(?![а-яёa-z])" if whole else ""), t)
    return [v for v, keys in C.KEY_VENDORS.items() if any(hit(k) for k in keys)]


PO_ABBR = re.compile(r"(?<![А-Яа-яЁёA-Za-z])ПО(?![А-Яа-яЁёA-Za-z])")  # «ПО» только заглавными, не предлог «по»


def _caps(text):
    letters = [c for c in text or "" if c.isalpha()]
    return len(letters) > 10 and sum(c.isupper() for c in letters) / len(letters) > 0.6


def is_software(text):
    if PO_ABBR.search(text or "") and not _caps(text):  # в заголовке капсом «ПО» = предлог «по»
        text = text + " программное обеспечение"
    t = " " + text.lower() + " "
    if any(re.search(r"(?<![а-яa-z])" + re.escape(w), t) for w in C.EXCLUDE_WORDS):
        return False
    return any(w in t for w in C.SOFTWARE_WORDS)


def days_left(deadline, today=None):
    if not deadline:
        return None
    today = today or date.today()
    d = deadline if isinstance(deadline, date) else datetime.fromisoformat(str(deadline)[:10]).date()
    return (d - today).days


def qualify(rec, today=None):
    """rec — dict с полями из schema.KEYS (заполняет сборщик + извлечение LLM).
    Добавляет vendors, days_left, fit, score, risks, reject_reason, margin_est."""
    text = _low(rec.get("title"), rec.get("items_text"), rec.get("tz_summary"))
    rec["vendors"] = rec.get("vendors") or ", ".join(detect_vendors(text))
    rec["days_left"] = days_left(rec.get("deadline"), today)
    req = _low(rec.get("requirements"), " ".join(rec.get("files") or []))
    if rec.get("competitive") is None:
        rec["competitive"] = any(w in req or w in text for w in C.COMPETITIVE_WORDS)
    extra = rec.get("llm_extra") if rec.get("llm") else [k for k, ws in C.EXTRA_REQ_WORDS.items() if any(w in req for w in ws)]
    rec["extra_req"] = ", ".join(extra)

    nmc = rec.get("nmc")
    if nmc is None and rec.get("store_sum"):
        nmc = rec["store_sum"]; rec["nmc_estimated"] = True
    reasons = []
    title = " " + (rec.get("title") or "").lower()
    if any(re.search(r"(?<![а-яa-z])" + re.escape(w), title) for w in C.TITLE_EXCLUDE_WORDS):
        reasons.append("не ПО")
    elif (rec.get("llm_is_software") is False) if rec.get("llm") else not is_software(
            " ".join(str(x) for x in (rec.get("title"), rec.get("items_text"), rec.get("tz_summary")) if x)):
        reasons.append("не ПО")
    if nmc is not None and nmc > C.MAX_NMC:
        reasons.append("сумма > 1 млн" + (" (оценка по каталогу)" if rec.get("nmc_estimated") else ""))
    if rec.get("competitive"):
        reasons.append("конкурсная процедура / доп. требования")
    if rec.get("smb_only"):
        reasons.append("только МСП")
    if rec["days_left"] is not None and rec["days_left"] < C.MIN_DAYS_TO_DEADLINE:
        reasons.append("срок приёма КП истёк")
    rec["reject_reason"] = "; ".join(reasons)

    risks = []
    pay = _low(rec.get("payment"))
    if "указать в кп" in pay or "оговарив" in pay or "на выбор" in pay:
        risks.append("оплата на выбор поставщика — предложить предоплату")
    elif "пост" in pay or "отсроч" in pay or "после" in pay:
        risks.append("постоплата")
    if not pay.strip():
        risks.append("оплата не указана")
    if rec["days_left"] is not None and rec["days_left"] < C.TIGHT_DEADLINE_DAYS:
        risks.append("сжатый срок")
    if rec.get("has_tz"):
        risks.append("есть ТЗ — проверить требования")
    if "заказчик" in _low(rec.get("contract")):
        risks.append("договор заказчика — к юристам")
    if rec.get("nmc") is None:
        risks.append("НМЦ не указана — оценка по каталогу")
    if extra:
        risks.append("доп. требования: " + ", ".join(extra))
    rec["risks"] = ", ".join(risks)

    # маржа: сумма по сайту (или НМЦ) * норматив вендора
    base = rec.get("store_sum") or nmc or 0
    vend = [v.strip() for v in rec["vendors"].split(",") if v.strip()]
    norm = max([C.MARGIN_NORMS.get(v, C.DEFAULT_MARGIN) for v in vend] or [C.DEFAULT_MARGIN])
    rec["margin_est"] = round(base * norm) if base else None

    W = C.WEIGHTS
    s = 0
    if nmc:
        s += W["sum"] * min(nmc / C.MAX_NMC, 1)
    dl = rec["days_left"]
    if dl is not None:
        s += W["deadline"] * (1 if dl >= 5 else max(dl, 0) / 5)
    if vend:
        s += W["vendor"]
    if "пред" in pay or "аванс" in pay or "50/50" in pay or "указать в кп" in pay or "оговарив" in pay or "на выбор" in pay:
        s += W["payment"]
    elif pay.strip():
        s += W["payment"] * 0.5
    if not rec.get("has_tz"):
        s += W["no_tz"]
    if rec["margin_est"]:
        s += W["margin"] * min(rec["margin_est"] / 100_000, 1)
    if rec.get("store_sum"):
        s += W["price_found"]
    rec["score"] = 0 if reasons else round(s)

    if reasons:
        rec["fit"] = "Не подходит"
    elif dl is not None and pay.strip() and not extra and (rec.get("items") or vend):
        # НМЦ на Bidzaar обычно скрыта — не требуем её; цены в КП берутся с store.softline.ru, нет цены — поле пустое
        rec["fit"] = "100%"
    else:
        rec["fit"] = "Частично"
    return rec
