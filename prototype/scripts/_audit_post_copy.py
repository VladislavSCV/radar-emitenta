import json
from pathlib import Path

cards = json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
c = cards[0]
print("=== CARD 0:", c.get("instrument_name"), "===")
print("\n-- lead/what/headline --")
print("headline:", c.get("headline"))
print("what:", c.get("what_happened"))
print("\n-- quote --")
print(c.get("quote"))
print("\n-- for_you --")
print(c.get("for_you"))
print("\n-- position_text --")
print(c.get("position_text"))
print("\n-- agent --")
aa = c.get("agent_assessment") or {}
for k in ("summary", "first_step", "next_step", "watchlist", "position_context", "scenarios", "why", "unknowns"):
    print(f"{k}:", aa.get(k))
print("\n-- trust --")
print(c.get("trust_report"))
print("\n-- motivators / why section --")
print("motivators:", c.get("post_motivators"))
print("signal_story:", c.get("signal_story"))
print("\n-- unknown --")
print(c.get("unknown"))
print("\n-- facts --")
for f in (c.get("post_facts") or []):
    print("-", f.get("k"), ":", f.get("v"))
print("\n-- suggestions --")
print(c.get("assistant_suggestions"))
print("\n-- thread --")
th = c.get("event_thread") or {}
print(th.get("title"), th.get("subtitle"), th.get("comments_hint"))
print(th.get("comments"))
