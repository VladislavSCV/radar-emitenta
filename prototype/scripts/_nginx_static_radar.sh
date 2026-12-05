#!/usr/bin/env bash
set -euo pipefail
# Статика радара с диска, пока docker-app падает на пароле Postgres.
cat >/etc/nginx/sites-available/t-invest-radar <<'EOF'
server {
    listen 80;
    listen [::]:80;
    server_name t-invest-radar.duckdns.org;

    location /.well-known/acme-challenge/ {
        root /var/www/certbot;
    }

    location / {
        return 301 https://t-invest-radar.duckdns.org$request_uri;
    }
}

server {
    listen 80;
    server_name 201.51.28.119;
    root /opt/radar/ui;
    index index.html;
    location / {
        try_files $uri $uri/ /index.html;
    }
}

server {
    listen 443 ssl default_server;
    listen [::]:443 ssl default_server;
    server_name t-invest-radar.duckdns.org;

    ssl_certificate     /etc/letsencrypt/live/t-invest-radar.duckdns.org/fullchain.pem;
    ssl_certificate_key /etc/letsencrypt/live/t-invest-radar.duckdns.org/privkey.pem;
    ssl_protocols TLSv1.2 TLSv1.3;

    add_header Clear-Site-Data "\"cache\", \"storage\"" always;
    add_header Cache-Control "no-store" always;

    root /opt/radar/ui;
    index index.html;

    location / {
        try_files $uri $uri/ /index.html;
    }
}
EOF
nginx -t
systemctl reload nginx
# stop crashing compose app so it doesn't fight; keep db if needed later
cd /opt/radar
docker compose -f /opt/radar/deploy/docker-compose.prod.yml --env-file /opt/radar/deploy/db.env stop app watch || true
echo '==== verify ===='
curl -skS -m 15 'https://t-invest-radar.duckdns.org/index.html?open=CNRU' | grep -c 'explain-cause-block' || true
curl -skS -m 15 'https://t-invest-radar.duckdns.org/cards.json' > /tmp/cards_pub.json
python3 - <<'PY'
import json
from pathlib import Path
cards=json.loads(Path('/tmp/cards_pub.json').read_text(encoding='utf-8'))
c=next((x for x in cards if (x.get('ticker') or '').upper()=='CNRU'), None)
print('PUBLIC_CNRU', bool(c))
ex=(c or {}).get('explain') or {}
print('PUBLIC_CAUSE_KIND', ex.get('cause_kind'))
print('PUBLIC_HAS_WHAT', bool(ex.get('what')))
print('PUBLIC_HAS_CAUSE', bool(ex.get('cause')))
print('PUBLIC_DATES', len(ex.get('dates') or []))
print('PUBLIC_CONTEXT', ex.get('context'))
print('PUBLIC_HEAD', (c or {}).get('headline'))
print('PUBLIC_PCT_IN_QUOTE', (c or {}).get('quote'))
PY
