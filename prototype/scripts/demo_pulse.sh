#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
.venv/bin/python run.py demo --client llm --enrich
.venv/bin/python scripts/fix_pulse_cards.py
.venv/bin/python - <<'PY'
import json
from pathlib import Path
cards=json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
print("cards", len(cards))
for c in cards:
    print("-", c.get("level"), c.get("event_type"), c.get("ticker"), "prompt" if c.get("assistant_prompt") else "NO", "live" if (c.get("price_series") or {}).get("source") else "-")
PY
# pack + publish
PUBLIC_URL="https://vladislavscv.github.io/radar-emitenta-demo/"
.venv/bin/python scripts/make_public_demo.py "$PUBLIC_URL"
bash scripts/publish_demo.sh
