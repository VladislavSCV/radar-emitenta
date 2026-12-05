#!/bin/bash
set -euo pipefail
cd /opt/radar
echo ---HOST_SRC---
ls src/radar/cbonds_watch.py src/radar/agent.py
grep -n scan_cbonds /opt/radar/src/radar/agent.py | head
echo ---REBUILD---
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml build --no-cache watch app
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml up -d --force-recreate watch app
sleep 5
echo ---ARGS---
docker inspect deploy-watch-1 --format='{{json .Config.Cmd}}'
echo
echo ---IN_IMAGE---
docker exec deploy-watch-1 ls /app/src/radar/cbonds_watch.py /app/src/radar/sources/cbonds.py
docker exec deploy-watch-1 python -c 'from radar.cbonds_watch import scan_cbonds_defaults; from radar.agent import watch_once; print("imports_ok")'
echo ---ONESHOT---
docker exec deploy-watch-1 python run.py watch --interval 0 2>&1 | tee /tmp/watch_once.out | tail -100
echo ---GREP_CBONDS---
grep -E 'cbonds|telegram|error|Traceback|outcome' /tmp/watch_once.out | head -40 || true
echo ---SITE---
curl -sS -o /dev/null -w '%{http_code}\n' https://t-invest-radar.duckdns.org/
echo ---TG---
curl -sS -o /dev/null -w '%{http_code}\n' --connect-timeout 8 https://api.telegram.org/ || echo TG_NET_FAIL
echo REBUILD_DONE
