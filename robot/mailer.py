"""Отправка отчёта и КП на почту. Два способа (настройки в .env на сервере, в коде их нет):
1) MAIL_WEBHOOK — веб-приложение Google Apps Script (docs/mail_relay.gs) отправляет письмо из Gmail по HTTPS.
   Нужен, если хостинг закрывает почтовые порты (DigitalOcean закрывает SMTP на новых серверах).
2) SMTP (SMTP_USER + пароль приложения Gmail)."""
import os, smtplib, mimetypes, base64, json
from email.message import EmailMessage


def _files(attachments):
    for p in attachments:
        mime = mimetypes.guess_type(p)[0] or "application/octet-stream"
        with open(p, "rb") as f:
            yield os.path.basename(p), mime, f.read()


def send(subject, body_html, attachments, to=None):
    to = to or os.environ["REPORT_TO"]
    hook = os.environ.get("MAIL_WEBHOOK")
    if hook:
        import requests
        payload = {"token": os.environ.get("MAIL_TOKEN", ""), "to": to, "subject": subject, "html": body_html,
                   "attachments": [{"name": n, "mime": m, "b64": base64.b64encode(b).decode()} for n, m, b in _files(attachments)]}
        r = requests.post(hook, data=json.dumps(payload), headers={"Content-Type": "text/plain"}, timeout=120)
        if r.status_code != 200 or "ok" not in r.text:
            raise RuntimeError(f"почтовый веб-хук ответил: {r.status_code} {r.text[:200]}")
        return
    host = os.environ.get("SMTP_HOST", "smtp.gmail.com"); port = int(os.environ.get("SMTP_PORT", "465"))
    user = os.environ["SMTP_USER"]; pwd = os.environ["SMTP_PASSWORD"].replace(" ", "")
    m = EmailMessage(); m["Subject"] = subject; m["From"] = user; m["To"] = to
    m.set_content("Отчёт во вложении."); m.add_alternative(body_html, subtype="html")
    for n, mime, b in _files(attachments):
        mt, st = mime.split("/")
        m.add_attachment(b, maintype=mt, subtype=st, filename=n)
    with smtplib.SMTP_SSL(host, port, timeout=30) as s:
        s.login(user, pwd); s.send_message(m)
