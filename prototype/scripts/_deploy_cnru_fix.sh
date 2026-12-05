#!/usr/bin/env bash
set -euo pipefail
HOST=root@201.51.28.119
ROOT=/home/vs/SCIENCE/Business/tb/prototype

cd "$ROOT"
.venv/bin/python -m pytest tests/test_shares.py -q
.venv/bin/python scripts/_refresh_cnru_card.py

ssh -o BatchMode=yes "$HOST" 'mkdir -p /tmp/radar_cnru /opt/radar/src/radar'
scp -o BatchMode=yes "$ROOT/src/radar/shares.py" "$HOST:/opt/radar/src/radar/shares.py"
scp -o BatchMode=yes "$ROOT/ui/cards.json" "$HOST:/opt/radar/ui/cards.json"
scp -o BatchMode=yes "$ROOT/ui/index.html" "$HOST:/opt/radar/ui/index.html" || true

ssh -o BatchMode=yes "$HOST" bash <<'EOF'
set -euo pipefail
docker cp /opt/radar/src/radar/shares.py deploy-watch-1:/app/src/radar/shares.py
docker cp /opt/radar/src/radar/shares.py deploy-app-1:/app/src/radar/shares.py || true
docker restart deploy-watch-1
sleep 4
# Замок на повторный TG по текущим дневным карточкам
docker exec deploy-watch-1 python - <<'PY'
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
    quote = c.get("quote") or ""
    pct = -1.0 if "сниз" in (c.get("headline") or "").lower() or " -" in quote else 1.0
    fp = share_fingerprint(ticker, day, pct, market="share")
    day_key = share_day_notice_key(ticker, day, market="share")
    store.mark_notice(fp, "telegram")
    store.mark_notice(day_key, "telegram")
    print("LOCKED", ticker, day, fp, day_key)
print("ok", store.notice_sent(share_day_notice_key("CNRU", "2026-11-30"), "telegram"))
PY
docker ps --format '{{.Names}} {{.Status}}' | grep deploy-watch
curl -fsSk 'https://t-invest-radar.duckdns.org/cards.json' -o /tmp/cnru_cards.json
python3 - <<'PY'
import json
from pathlib import Path
cards=json.loads(Path("/tmp/cnru_cards.json").read_text(encoding="utf-8"))
c=next(x for x in cards if (x.get("ticker") or "").upper()=="CNRU")
ex=c.get("explain") or {}
aa=c.get("agent_assessment") or {}
what=ex.get("what") or c.get("what_happened") or ""
cause=ex.get("cause") or ""
print("HAS_WATER1", "не сообщение эмитента" in what.lower())
print("HAS_WATER2", "мы пишем это только" in cause.lower())
print("CAUSE_KIND", ex.get("cause_kind"))
print("WHAT", what[:200])
print("CAUSE", cause[:220])
print("NEXT", (ex.get("next_step") or "")[:240])
print("FIRST", (aa.get("first_step") or "")[:200])
print("AGENT_NEXT", (aa.get("next_step") or "")[:200])
print("WATCH", (aa.get("watchlist") or "")[:160])
PY
EOF
