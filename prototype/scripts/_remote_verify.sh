#!/bin/bash
set -euo pipefail
cd /opt/radar
echo '=== files on host ==='
ls -la src/radar/cbonds_watch.py src/radar/sources/cbonds.py src/radar/agent.py
grep -n 'scan_cbonds_defaults\|cbonds_watch' src/radar/agent.py | head
echo '=== files in watch container ==='
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml exec -T watch \
  ls -la /app/src/radar/cbonds_watch.py /app/src/radar/sources/cbonds.py
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml exec -T watch \
  python -c 'import radar.cbonds_watch as m; print("import_ok", m.__file__)'
echo '=== watch ps/logs ==='
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml ps
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml logs --tail=60 watch
echo '=== env flags present (names only) ==='
grep -E '^(CBONDS_|RADAR_CBONDS_)' .env | cut -d= -f1 || true
echo '=== site ==='
curl -sS -o /dev/null -w 'site_http=%{http_code}\n' https://t-invest-radar.duckdns.org/ || true
echo VERIFY_DONE
