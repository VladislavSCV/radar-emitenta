#!/usr/bin/env bash
set -euo pipefail
ssh -o BatchMode=yes root@201.51.28.119 bash <<'EOF'
set -euo pipefail
docker exec deploy-watch-1 python -c '
from radar.shares import share_day_notice_key, share_fingerprint
from radar.store import open_store
import json
from pathlib import Path
cards = json.loads(Path("/app/ui/cards.json").read_text(encoding="utf-8"))
store = open_store()
for c in cards:
    if c.get("event_type") != "price_move":
        continue
    ticker = c.get("ticker") or ""
    day = (c.get("source_date") or "")[:10]
    if not ticker or not day:
        continue
    headline = (c.get("headline") or "").lower()
    pct = -1.0 if "сниз" in headline else 1.0
    fp = share_fingerprint(ticker, day, pct, market="share")
    day_key = share_day_notice_key(ticker, day, market="share")
    store.mark_notice(fp, "telegram")
    store.mark_notice(day_key, "telegram")
    print("LOCKED", ticker, day, fp)
print("CNRU", store.notice_sent(share_day_notice_key("CNRU", "2026-11-30"), "telegram"))
'
docker logs deploy-watch-1 --tail 8 2>&1 | tail -n 8
EOF
