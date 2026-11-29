#!/bin/bash
set -e
cd /home/vs/SCIENCE/Business/tb/prototype
code=$(curl -s -o /dev/null -w "%{http_code}" http://127.0.0.1:8765/)
echo "http=$code"
curl -s http://127.0.0.1:8765/cards.json > /tmp/cards_check.json
.venv/bin/python <<'PY'
import json
d=json.load(open("/tmp/cards_check.json",encoding="utf-8"))
live=sum(1 for c in d if (c.get("price_series") or {}).get("source"))
ver=sum(1 for c in d if c.get("verified"))
print(f"n={len(d)} verified={ver} live_prices={live}")
print("issuers:", [c.get("issuer_name") for c in d[:5]])
PY
