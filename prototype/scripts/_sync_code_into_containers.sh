#!/usr/bin/env bash
set -euo pipefail
HOST=root@201.51.28.119
ssh -o BatchMode=yes "$HOST" bash <<'EOF'
set -euo pipefail
for c in deploy-watch-1 deploy-app-1; do
  for f in freshness.py telegram_demo.py disclosure_alert.py agent.py shares.py; do
    docker cp "/opt/radar/src/radar/$f" "$c:/app/src/radar/$f"
  done
done
docker restart deploy-watch-1 deploy-app-1
sleep 3
docker ps --format '{{.Names}} {{.Status}}' | grep deploy
docker exec deploy-watch-1 python - <<'PY'
from radar.freshness import bond_event_fresh, share_day_fresh
from datetime import date
today = date(2026, 11, 30)
assert share_day_fresh(date(2026, 11, 30), today)
assert share_day_fresh(date(2026, 11, 27), today)
assert not share_day_fresh(date(2026, 11, 20), today)
assert not bond_event_fresh(pay_date="2027-03-16", today=today, unseen=True)
assert not bond_event_fresh(pay_date="2026-10-01", today=today, unseen=True)
assert bond_event_fresh(pay_date="2026-11-28", today=today)
print("CONTAINER_FRESHNESS_OK")
print(open("/app/src/radar/freshness.py", encoding="utf-8").readline().strip())
PY
docker logs deploy-watch-1 --tail 15 2>&1 || true
EOF
