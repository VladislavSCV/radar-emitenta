#!/bin/bash
set -euo pipefail
cd /opt/radar
chmod 600 .env || true
if [ ! -s deploy/db.env ]; then
  pw=$(openssl rand -hex 16)
  printf 'RADAR_DB_PASSWORD=%s\n' "$pw" > deploy/db.env
  chmod 600 deploy/db.env
fi
rm -f /etc/nginx/sites-enabled/t-invest-rada
cp /opt/radar/deploy/nginx-radar.conf /etc/nginx/sites-available/t-invest-radar
if ! grep -q "listen 443" /etc/nginx/sites-available/t-invest-radar; then
  echo "t-invest-radar nginx config has no HTTPS server block; refuse to reload" >&2
  exit 1
fi
ln -sfn /etc/nginx/sites-available/t-invest-radar /etc/nginx/sites-enabled/t-invest-radar
nginx -t
systemctl reload nginx
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml up -d --build
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml ps
