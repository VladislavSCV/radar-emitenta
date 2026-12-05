#!/bin/bash
set -euo pipefail
cd /opt/radar
echo ---PS---
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml ps
echo ---ARGS---
docker inspect deploy-watch-1 --format='{{json .Config.Cmd}}'
echo
echo ---LOGS---
docker logs --tail 100 deploy-watch-1 2>&1 || true
echo ---SITE---
curl -sS -o /dev/null -w '%{http_code}\n' https://t-invest-radar.duckdns.org/ || echo SITE_FAIL
echo ---CBONDS_FLAGS---
grep -E '^RADAR_CBONDS_|^CBONDS_LOGIN=' .env | sed 's/=.*/=set/' || true
echo ---TG_PROBE---
curl -sS -o /dev/null -w '%{http_code}\n' --connect-timeout 8 https://api.telegram.org/ || echo TG_NET_FAIL
echo CHECK_DONE
