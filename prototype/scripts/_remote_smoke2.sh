#!/bin/bash
set -euo pipefail
docker cp /tmp/_smoke_cbonds_in_container.py deploy-watch-1:/tmp/smoke.py
echo ---CBONDS_SMOKE---
docker exec deploy-watch-1 python /tmp/smoke.py || echo SMOKE_FAIL:$?
echo ---WAIT_CYCLE---
sleep 70
echo ---PS---
docker ps --filter name=deploy --format '{{.Names}} {{.Status}} {{.Command}}'
echo ---LOGS---
docker logs --tail 60 deploy-watch-1 2>&1 || true
echo ---SITE---
curl -sS -o /dev/null -w '%{http_code}\n' https://t-invest-radar.duckdns.org/
echo ---TG---
curl -sS -o /dev/null -w '%{http_code}\n' --connect-timeout 8 https://api.telegram.org/ || echo TG_NET_FAIL
echo DONE2
