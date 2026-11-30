#!/bin/bash
set -euo pipefail
echo "HTTP"
curl -sS -m 20 -o /dev/null -w '%{http_code}\n' http://t-invest-radar.duckdns.org/
echo "CERTBOT"
command -v certbot || true
echo "SITE"
ls -l /etc/nginx/sites-enabled/t-invest-radar
