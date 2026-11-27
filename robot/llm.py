"""ИИ-квалификация закупки через Claude API: читает описание и состав закупки и возвращает условия в строгом JSON.
Включается, если на сервере задан ANTHROPIC_API_KEY. Без ключа робот работает на правилах (extract.py)."""
import json, os

MODEL = os.environ.get("ROBOT_MODEL", "claude-opus-5-5")

SCHEMA = {
    "type": "object",
    "properties": {
        "is_software": {"type": "boolean", "description": "Закупка ПО/лицензий/подписок/техподдержки ПО (не оборудование, не работы)"},
        "vendors": {"type": "array", "items": {"type": "string"}},
        "payment": {"type": "string", "description": "Порядок оплаты кратко: предоплата/постоплата N дней/аванс X%/на выбор поставщика/не указан"},
        "prepayment": {"type": "boolean"},
        "contract": {"type": "string", "enum": ["без договора", "по шаблону поставщика", "по шаблону заказчика", "не указан"]},
        "kp_validity_days": {"type": ["integer", "null"], "description": "Минимальный срок действия КП в днях, если указан"},
        "has_tz": {"type": "boolean"},
        "tz_summary": {"type": "string", "description": "1–2 предложения: что требует ТЗ/документация"},
        "smb_only": {"type": "boolean", "description": "Участвовать могут только субъекты МСП"},
        "competitive": {"type": "boolean", "description": "Конкурсная процедура: обеспечение заявки/исполнения, аукцион, 44/223-ФЗ"},
        "extra_requirements": {"type": "array", "items": {"type": "string"},
                               "description": "Требования к поставщику сверх КП с ценой и сроком: партнёрский статус, опыт, анкеты, NDA и т.п."},
        "items": {"type": "array", "items": {"type": "object", "properties": {
            "name": {"type": "string"}, "qty": {"type": "integer"}, "search_query": {"type": "string",
            "description": "Короткий запрос для поиска товара в каталоге store.softline.ru (вендор + продукт)"}},
            "required": ["name", "qty", "search_query"], "additionalProperties": False}},
    },
    "required": ["is_software", "vendors", "payment", "prepayment", "contract", "kp_validity_days", "has_tz",
                 "tz_summary", "smb_only", "competitive", "extra_requirements", "items"],
    "additionalProperties": False,
}

PROMPT = """Ты аналитик отдела продаж Softline. Разбери закупку с торговой площадки и заполни поля строго по тексту.
Если сведений нет, ставь «не указан», false или null, не придумывай. Позиции бери из списка позиций, а если его нет — из описания.

Закупка:
Название: {title}
Заказчик: {customer}
Срок приёма КП: {deadline}
Описание: {description}
Вложения: {files}
Позиции: {items}"""


def available():
    return bool(os.environ.get("ANTHROPIC_API_KEY"))


def analyze(rec):
    """Дополняет rec полями от модели. Возвращает usage (токены) для расчёта стоимости или None."""
    import anthropic
    client = anthropic.Anthropic()
    msg = PROMPT.format(title=rec.get("title"), customer=rec.get("customer"), deadline=rec.get("deadline"),
                        description=(rec.get("description") or "")[:6000], files=", ".join(rec.get("files") or []),
                        items=json.dumps(rec.get("items") or [], ensure_ascii=False)[:4000])
    resp = client.beta.messages.create(
        model=MODEL, max_tokens=4000,
        output_config={"effort": "low", "format": {"type": "json_schema", "schema": SCHEMA}},
        betas=["server-side-fallback-2026-07-01"], fallbacks="default",
        messages=[{"role": "user", "content": msg}],
    )
    if resp.stop_reason == "refusal":
        return None
    data = json.loads(next(b.text for b in resp.content if b.type == "text"))
    rec["llm"] = True
    rec["payment"] = data["payment"]
    rec["contract"] = data["contract"]
    rec["kp_validity_days"] = data["kp_validity_days"]
    rec["kp_validity"] = f"не менее {data['kp_validity_days']} дн." if data["kp_validity_days"] else "не указан"
    rec["has_tz"] = data["has_tz"]; rec["tz_summary"] = data["tz_summary"]
    rec["smb_only"] = data["smb_only"]; rec["competitive"] = data["competitive"]
    rec["llm_extra"] = data["extra_requirements"]; rec["llm_is_software"] = data["is_software"]
    if data["vendors"]:
        rec["vendors"] = ", ".join(data["vendors"])
    if data["items"] and not any(i.get("name") for i in rec.get("items") or []):
        rec["items"] = [{"name": i["name"], "qty": i["qty"]} for i in data["items"]]
    for it, li in zip(rec.get("items") or [], data["items"]):
        it["search_query"] = li["search_query"]
    return {"input_tokens": resp.usage.input_tokens, "output_tokens": resp.usage.output_tokens}
