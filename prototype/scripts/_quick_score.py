import json
from pathlib import Path
cards = json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
print("n", len(cards))
for c in cards:
    hp = c.get("holder_position") or {}
    print("-", c.get("instrument_name"), c.get("event_type"), "ver", c.get("verified"),
          "fav", hp.get("in_favorites"), "demo", hp.get("demo"),
          "agent_ctx", ((c.get("agent_assessment") or {}).get("position_context") or "")[:70])
port = json.loads(Path("data/my_portfolio.json").read_text(encoding="utf-8")) if Path("data/my_portfolio.json").exists() else {}
print("fav_bonds", port.get("favorites_bonds_n"), "held", port.get("bonds_n"))
