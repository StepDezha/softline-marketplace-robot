"""Извлечение условий из описания и вложений закупки (правила; LLM-уточнение — при наличии ключа)."""
import re

def _find(pats, t):
    for p in pats:
        m = re.search(p, t, re.I | re.S)
        if m:
            return m.group(0).strip()[:120]
    return ""


def extract(rec):
    t = (rec.get("description") or "") + "\n" + " ".join(rec.get("files") or [])
    tl = t.lower(); files = " ".join(rec.get("files") or []).lower()
    rec["payment"] = rec.get("payment") or _find([
        r"оплат[аы][^\n.;]{0,80}", r"предоплат[^\n.;]{0,60}", r"постоплат[^\n.;]{0,60}",
        r"аванс[^\n.;]{0,60}", r"отсрочк[^\n.;]{0,60}", r"\b\d{2,3}\s*/\s*\d{2,3}\b"], t)
    rec["payment"] = re.sub(r"^(?:условия\s+)?оплат[аы]\s*[:\-–]?\s*", "", rec["payment"] or "", flags=re.I).strip()
    if re.fullmatch(r"\d{2,3}\s*/\s*\d{2,3}", rec["payment"] or ""):
        rec["payment"] = f"Аванс/постоплата {rec['payment']}"
    rec["has_tz"] = bool(re.search(r"техническ\w* задани|\bтз\b|спецификац", tl))
    if "договор" in files:
        rec["contract"] = "по шаблону заказчика (приложен)"
    elif "договор поставщика" in tl or "договор участника" in tl:
        rec["contract"] = "по шаблону поставщика"
    elif "без договора" in tl or "по счету" in tl or "по счёту" in tl:
        rec["contract"] = "без договора (счёт)"
    else:
        rec["contract"] = "не указан"
    m = re.search(r"(срок\w* действия\s+(?:коммерческого\s+)?(?:предложения|кп)[^\n.;]{0,60})", t, re.I)
    rec["kp_validity"] = m.group(1) if m else "не указан"
    d = re.search(r"не менее\s+(\d+)\s*(?:календарных\s+|рабочих\s+)?дн", rec["kp_validity"] or "", re.I)
    rec["kp_validity_days"] = int(d.group(1)) if d else None
    rec["smb_only"] = bool(rec.get("smb_only")) or bool(re.search(r"только\s+(?:для\s+)?(?:субъект\w*\s+)?мсп|субъект\w* малого и среднего", tl))
    rec["requirements"] = t
    extra = [w for w in ["паспорт", "устав", "статус официального партнер", "обеспечени", "сертификат", "опыт"] if w in tl]
    rec["extra_docs"] = ", ".join(extra)
    rec["items_text"] = " ".join(i.get("name") or "" for i in rec.get("items") or []) + " " + " ".join(rec.get("tags") or [])
    rec["tz_summary"] = (rec.get("description") or "")[:300]
    return rec
