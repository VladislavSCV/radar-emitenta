#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes root@201.51.28.119 bash <<'EOF'
set -euo pipefail
docker exec deploy-watch-1 python -c 'from radar.freshness import bond_event_fresh, share_day_fresh; from datetime import date; t=date(2026,11,30); assert share_day_fresh(date(2026,11,27),t); assert not bond_event_fresh(pay_date="2027-03-16",today=t,unseen=True); assert not bond_event_fresh(pay_date="2026-10-01",today=t,unseen=True); print("OK", open("/app/src/radar/freshness.py",encoding="utf-8").readline().strip())'
curl -fsSk https://t-invest-radar.duckdns.org/cards.json -o /tmp/cards_pub.json
python3 -c 'import json;from pathlib import Path;c=json.loads(Path("/tmp/cards_pub.json").read_text(encoding="utf-8"));print("N",len(c));print([x.get("ticker") for x in c]);print("CNRU",any((x.get("ticker") or "").upper()=="CNRU" for x in c))'
docker ps --format '{{.Names}} {{.Status}}' | grep deploy-watch
EOF
