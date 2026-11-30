#!/bin/bash
set -euo pipefail
DEBIAN_FRONTEND=noninteractive apt-get update -qq
DEBIAN_FRONTEND=noninteractive apt-get install -y -qq python3-certbot-nginx
certbot --nginx -d t-invest-radar.duckdns.org --non-interactive --agree-tos --register-unsafely-without-email --redirect
nginx -t
echo HTTPS_DONE
curl -sS -m 20 -o /dev/null -w 'https:%{http_code}\n' https://t-invest-radar.duckdns.org/
