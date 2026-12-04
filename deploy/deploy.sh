#!/usr/bin/env bash
set -e

APP_DIR="/home/minierp/miniERP"
SRC_DIR="/mnt/d/miniERP"

mkdir -p "$APP_DIR"
rsync -a --delete \
  --exclude '.venv/' \
  --exclude '__pycache__/' \
  --exclude '*.pyc' \
  --exclude '.git/' \
  --exclude 'staticfiles/' \
  --exclude 'db.sqlite3' \
  "$SRC_DIR/" "$APP_DIR/"

if [ ! -f "$APP_DIR/db.sqlite3" ] && [ -f "$SRC_DIR/db.sqlite3" ]; then
  cp "$SRC_DIR/db.sqlite3" "$APP_DIR/db.sqlite3"
fi

if [ ! -d "$APP_DIR/.venv" ]; then
  python3 -m venv "$APP_DIR/.venv"
fi

"$APP_DIR/.venv/bin/pip" install --upgrade pip
"$APP_DIR/.venv/bin/pip" install -r "$APP_DIR/requirements.txt" gunicorn

cd "$APP_DIR"
"$APP_DIR/.venv/bin/python" manage.py migrate --noinput
"$APP_DIR/.venv/bin/python" manage.py collectstatic --noinput

if [ ! -f "$APP_DIR/.seeded" ]; then
  "$APP_DIR/.venv/bin/python" manage.py seed_demo
  touch "$APP_DIR/.seeded"
fi

chown -R www-data:www-data /home/minierp

cp "$APP_DIR/deploy/minierp-backend.service" /etc/systemd/system/minierp-backend.service
cp "$APP_DIR/deploy/nginx-minierp.conf" /etc/nginx/sites-available/minierp
ln -sf /etc/nginx/sites-available/minierp /etc/nginx/sites-enabled/minierp

systemctl daemon-reload
systemctl enable minierp-backend.service
systemctl restart minierp-backend.service

nginx -t
systemctl reload nginx

echo "MiniERP deployed and active on port 3333!"
