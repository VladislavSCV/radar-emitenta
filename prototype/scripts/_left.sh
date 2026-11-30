#!/bin/bash
python3 - <<'PY'
from pathlib import Path
env = {}
for line in Path("/opt/radar/.env").read_text(encoding="utf-8").splitlines():
    if not line or line.startswith("#") or "=" not in line:
        continue
    k, v = line.split("=", 1)
    env[k.strip()] = v.strip().strip('"').strip("'")
print("telegram_token", bool(env.get("TELEGRAM_BOT_TOKEN")))
print("telegram_chat", bool(env.get("TELEGRAM_CHAT_ID")))
PY
docker exec deploy-db-1 psql -U radar -d radar -c "select id, outcome, finished_at from runs order by id desc limit 1;"
python3 - <<'PY'
import json
from pathlib import Path
p = Path("/opt/radar/ui/cards.json")
if not p.exists():
    print("cards", "missing")
else:
    cards = json.loads(p.read_text(encoding="utf-8"))
    print("cards", len(cards))
    for c in cards:
        print("-", c.get("instrument_name") or c.get("issuer_name"), c.get("level"))
PY
