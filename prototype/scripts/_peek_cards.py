import json
from pathlib import Path
cards = json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
for c in cards:
    print("=" * 40)
    print(c.get("ticker"), c.get("event_type"), "for_you_source=", c.get("for_you_source"))
    print("quote:", (c.get("quote") or "")[:160])
    print("for_you:", (c.get("for_you") or "")[:220])
    print("push:", c.get("push_body"))
    sug = (c.get("assistant_suggestions") or [""])[0]
    print("ask0:", sug)
    th = c.get("event_thread") or {}
    print("thread demo=", th.get("demo"), "holders=", th.get("holders_in_thread"))
