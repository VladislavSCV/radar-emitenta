import json
from pathlib import Path

cards = json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
for c in cards:
    print("=" * 40)
    print(c.get("ticker"), c.get("instrument_name"), c.get("event_type"), "verified=", c.get("verified"), "affects=", c.get("affects"))
    print("headline:", c.get("headline"))
    print("quote:", c.get("quote"))
    print("warnings:", c.get("warnings"))
    print("source_text:", (c.get("source_text") or "")[:400])
