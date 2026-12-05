#!/usr/bin/env bash
set -euo pipefail
HOST=root@201.51.28.119
ROOT=/home/vs/SCIENCE/Business/tb/prototype

ssh -o BatchMode=yes "$HOST" 'mkdir -p /tmp/radar_fresh_src /opt/radar/src/radar /opt/radar/docs'

scp -o BatchMode=yes \
  "$ROOT/src/radar/freshness.py" \
  "$ROOT/src/radar/telegram_demo.py" \
  "$ROOT/src/radar/disclosure_alert.py" \
  "$ROOT/src/radar/agent.py" \
  "$ROOT/src/radar/shares.py" \
  "$HOST:/tmp/radar_fresh_src/"

scp -o BatchMode=yes "$ROOT/docs/honesty_now.md" "$HOST:/opt/radar/docs/honesty_now.md"
scp -o BatchMode=yes "$ROOT/scripts/_prune_fresh_cards.py" "$HOST:/tmp/_prune_fresh_cards.py"

ssh -o BatchMode=yes "$HOST" bash <<'EOF'
set -euo pipefail
cp /tmp/radar_fresh_src/*.py /opt/radar/src/radar/
cd /opt/radar
export PYTHONPATH=/opt/radar/src
python3 /tmp/_prune_fresh_cards.py /opt/radar/ui/cards.json
echo '==== docker ===='
docker ps -a --format '{{.Names}} {{.Status}}' | head -n 30 || true
if [ -f /opt/radar/deploy/docker-compose.prod.yml ]; then
  docker compose -f /opt/radar/deploy/docker-compose.prod.yml --env-file /opt/radar/deploy/db.env ps || true
fi
echo '==== public ===='
curl -fsSk https://t-invest-radar.duckdns.org/cards.json -o /tmp/cards_pub.json
python3 - <<'PY'
import json
from pathlib import Path
cards = json.loads(Path("/tmp/cards_pub.json").read_text(encoding="utf-8"))
print("PUBLIC_N", len(cards))
print("TICKERS", [c.get("ticker") for c in cards])
print("HAS_CNRU", any((c.get("ticker") or "").upper() == "CNRU" for c in cards))
for c in cards:
    print(c.get("ticker"), c.get("event_type"), c.get("source_date"), (c.get("headline") or "")[:55])
PY
EOF
