// Почтовый релей робота: Google Apps Script отправляет письмо из вашего Gmail.
// Развёртывание: Начать развёртывание → Веб-приложение → Выполнять от имени: «Я», Доступ: «Все».
// TOKEN — любая секретная строка; та же строка пишется в .env на сервере как MAIL_TOKEN.
const TOKEN = 'ЗАМЕНИТЕ_НА_СВОЙ_СЕКРЕТ';

function doPost(e) {
  const d = JSON.parse(e.postData.contents);
  if (d.token !== TOKEN) return ContentService.createTextOutput('forbidden');
  const files = (d.attachments || []).map(a => Utilities.newBlob(Utilities.base64Decode(a.b64), a.mime, a.name));
  GmailApp.sendEmail(d.to, d.subject, 'Отчёт во вложении.', {htmlBody: d.html, attachments: files, name: 'Робот закупок ПО'});
  return ContentService.createTextOutput('ok');
}
