#!/bin/bash
set -euo pipefail
cd /opt/rada
sleep 3
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml up -d --build
sleep 5
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml ps
echo '--- watch logs ---'
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml logs --tail=80 watch
echo '--- code check ---'
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml exec -T watch \
  python -c 'from radar.cbonds_watch import scan_cbonds_defaults; print("cbonds_watch_ok")'
echo '--- site ---'
curl -sS -o /dev/null -w 'site_http=%{http_code}\n' https://t-invest-radar.duckdns.org/ || true
echo RETRY_DONE
