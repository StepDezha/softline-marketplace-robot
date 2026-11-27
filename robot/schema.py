"""Колонки реестра закупок (Google Таблица, Excel, CSV)."""
COLUMNS = [
    ("found_date", "Дата обнаружения"), ("platform", "Площадка"), ("purchase_id", "№ закупки"),
    ("url", "Ссылка"), ("customer", "Заказчик"), ("title", "Предмет закупки"),
    ("vendors", "Вендоры"), ("nmc", "НМЦ, руб."), ("deadline", "Срок приёма КП"),
    ("days_left", "Дней до срока"), ("kp_validity", "Мин. срок действия КП"),
    ("payment", "Порядок оплаты"), ("contract", "Формат договора"), ("has_tz", "ТЗ"),
    ("tz_summary", "Кратко по ТЗ"), ("smb_only", "Только МСП"), ("competitive", "Конкурсная процедура"),
    ("store_sum", "Сумма по store.softline.ru"), ("margin_est", "Оценка маржи, руб."),
    ("fit", "Соответствие"), ("score", "Приоритет, 0–100"), ("risks", "Риски"),
    ("reject_reason", "Причина отсева"), ("kp_file", "Файл КП"),
]
KEYS = [k for k, _ in COLUMNS]
HEADERS = [h for _, h in COLUMNS]
