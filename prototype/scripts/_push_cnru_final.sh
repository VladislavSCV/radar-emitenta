#!/usr/bin/env bash
set -euo pipefail
HOST=root@201.51.28.119
ROOT=/home/vs/SCIENCE/Business/tb/prototype
scp -o BatchMode=yes "$ROOT/src/radar/shares.py" "$HOST:/opt/radar/src/radar/shares.py"
scp -o BatchMode=yes "$ROOT/ui/cards.json" "$HOST:/opt/radar/ui/cards.json"
ssh -o BatchMode=yes "$HOST" bash <<'EOF'
set -euo pipefail
docker cp /opt/radar/src/radar/shares.py deploy-watch-1:/app/src/radar/shares.py
docker cp /opt/radar/src/radar/shares.py deploy-app-1:/app/src/radar/shares.py
docker restart deploy-watch-1
sleep 3
# ui уже смонтирован — cards.json на месте
curl -fsSk 'https://t-invest-radar.duckdns.org/cards.json' -o /tmp/cnru_cards.json
python3 - <<'PY'
import json
from pathlib import Path
cards=json.loads(Path("/tmp/cnru_cards.json").read_text(encoding="utf-8"))
c=next(x for x in cards if (x.get("ticker") or "").upper()=="CNRU")
ex=c.get("explain") or {}
aa=c.get("agent_assessment") or {}
print("WATER1", "не сообщение эмитента" in (ex.get("what") or "").lower())
print("WATER2", "мы пишем это только" in (ex.get("cause") or "").lower())
print("KIND", ex.get("cause_kind"))
print("WHAT", (ex.get("what") or "")[:160])
print("NEXT", (ex.get("next_step") or "")[:220])
print("FIRST", (aa.get("first_step") or "")[:180])
print("ANEW", (aa.get("next_step") or "")[:180])
PY
EOF
