#!/usr/bin/env bash
# Установка робота на сервер Ubuntu (DigitalOcean). Запуск: bash install.sh
set -e
DIR=$(cd "$(dirname "$0")" && pwd)
apt-get update -qq && apt-get install -y -qq python3-venv >/dev/null
python3 -m venv "$DIR/.venv" && "$DIR/.venv/bin/pip" install -q -r "$DIR/requirements.txt"
[ -f "$DIR/.env" ] || cp "$DIR/.env.example" "$DIR/.env"
# Стенд как служба systemd на порту 8080
cat > /etc/systemd/system/softline-robot-web.service <<UNIT
[Unit]
Description=Softline marketplace robot web stand
After=network.target
[Service]
WorkingDirectory=$DIR
EnvironmentFile=$DIR/.env
ExecStart=$DIR/.venv/bin/python -m robot.web
Restart=always
[Install]
WantedBy=multi-user.target
UNIT
systemctl daemon-reload && systemctl enable --now softline-robot-web
# Ежедневный прогон в 07:00 МСК (04:00 UTC)
( crontab -l 2>/dev/null | grep -v 'robot.main' ; echo "0 4 * * * cd $DIR && git pull -q; set -a && . ./.env && set +a && .venv/bin/python -m robot.main >> $DIR/run.log 2>&1" ) | crontab -
ufw allow 8080/tcp >/dev/null 2>&1 || true
echo "Готово. Стенд: http://$(curl -s ifconfig.me):8080  Первый прогон: cd $DIR && set -a && . ./.env && set +a && .venv/bin/python -m robot.main --no-mail"
