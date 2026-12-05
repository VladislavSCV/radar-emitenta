#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
.venv/bin/python run.py sources pull --source tinvest --query МГКЛ
.venv/bin/python run.py run --input data/sandbox_events.txt --client auto --enrich
.venv/bin/python scripts/fix_pulse_cards.py
.venv/bin/python - <<'PY'
import json
from pathlib import Path
cards=json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
print("cards", len(cards))
for c in cards:
    print("-", c.get("level"), c.get("event_type"), "affects=", c.get("affects"),
          "|", (c.get("push_title") or "")[:50],
          "| verified=", c.get("verified"),
          "|", (c.get("headline") or "")[:60])
PY
echo "open: http://127.0.0.1:8765/"
