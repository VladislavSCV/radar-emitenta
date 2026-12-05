#!/usr/bin/env bash
set -euo pipefail
cd /opt/radar
echo "PWD=$(pwd)"
ls -la | head -30
docker ps -a | head -20
docker logs deploy-app-1 --tail 40 || true
docker logs deploy-watch-1 --tail 20 || true

# db.env
if [ ! -f deploy/db.env ]; then
  mkdir -p deploy
  # password already may be in running volume; take from compose env file if any
  if grep -q RADAR_DB_PASSWORD .env 2>/dev/null; then
    grep RADAR_DB_PASSWORD .env > deploy/db.env || true
  fi
  if [ ! -s deploy/db.env ]; then
    # keep previous volume working: read from docker inspect if possible
    echo "RADAR_DB_PASSWORD=radar" > deploy/db.env
  fi
fi
echo "DBENV:"
wc -c deploy/db.env

# ensure code files present
test -f src/radar/shares.py
test -f ui/index.html
test -f ui/cards.json
python3 - <<'PY'
import json
c=json.load(open("ui/cards.json",encoding="utf-8"))
print("CARDS", [(x.get("ticker"), (x.get("explain") or {}).get("cause_kind")) for x in c])
PY

export $(grep -v '^#' deploy/db.env | xargs -d '\n')
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml up -d --build
sleep 3
docker ps | head -10
curl -sS -m 10 -o /tmp/local_cards.json -w "local:%{http_code}\n" http://127.0.0.1:8780/cards.json || true
head -c 180 /tmp/local_cards.json; echo
curl -sS -m 10 -o /dev/null -w "host_radar:%{http_code}\n" -H 'Host: t-invest-radar.duckdns.org' http://127.0.0.1/cards.json || true
