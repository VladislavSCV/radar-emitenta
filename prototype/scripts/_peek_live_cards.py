import json
from pathlib import Path
for c in json.loads(Path("ui/cards.json").read_text(encoding="utf-8")):
    hp = c.get("holder_position") or {}
    print("=" * 40)
    print(c.get("instrument_name"), c.get("event_type"), c.get("level"), "verified", c.get("verified"))
    print("demo", hp.get("demo"), "in_port", hp.get("in_portfolio"), "in_fav", hp.get("in_favorites"), "qty", hp.get("qty"))
    print("position_text:", (c.get("position_text") or "")[:160])
    print("for_you:", (c.get("for_you") or "")[:200])
