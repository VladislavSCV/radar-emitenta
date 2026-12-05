#!/usr/bin/env bash
set -euo pipefail
echo "== docker =="
docker ps -a --format '{{.Names}} {{.Status}} {{.Image}}' | grep -i radar || true
echo "== paths =="
ls -la /opt 2>/dev/null | head -40 || true
ls -la /opt/radar 2>/dev/null | head || echo 'no /opt/radar'
find /home /var/www /srv /opt -maxdepth 4 -type d -name 'radar*' 2>/dev/null | head -30 || true
find /etc -name '*radar*' 2>/dev/null | head -20 || true
echo "== curl local host =="
curl -sS -m 8 -D- -o /tmp/radar_body.html -H 'Host: t-invest-radar.duckdns.org' http://127.0.0.1/ || true
head -c 300 /tmp/radar_body.html 2>/dev/null; echo
echo "== public =="
curl -skS -m 12 -D- -o /tmp/radar_pub.html https://t-invest-radar.duckdns.org/ || true
head -c 300 /tmp/radar_pub.html 2>/dev/null; echo
