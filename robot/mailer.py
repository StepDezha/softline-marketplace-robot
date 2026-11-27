"""Отправка отчёта и КП на почту через SMTP. Логин и пароль приложения лежат в .env на сервере, в коде их нет."""
import os, smtplib, mimetypes
from email.message import EmailMessage


def send(subject, body_html, attachments, to=None):
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com"); port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ["SMTP_USER"]; pwd = os.environ["SMTP_PASSWORD"]
    to = to or os.environ["REPORT_TO"]
    m = EmailMessage(); m["Subject"] = subject; m["From"] = user; m["To"] = to
    m.set_content("Отчёт во вложении."); m.add_alternative(body_html, subtype="html")
    for p in attachments:
        ct = (mimetypes.guess_type(p)[0] or "application/octet-stream").split("/")
        with open(p, "rb") as f:
            m.add_attachment(f.read(), maintype=ct[0], subtype=ct[1], filename=os.path.basename(p))
    with smtplib.SMTP_SSL(host, port) as s:
        s.login(user, pwd); s.send_message(m)
