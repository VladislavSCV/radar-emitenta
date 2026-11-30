import json
from pathlib import Path

c = json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
for x in c:
    print("---", x.get("ticker"))
    for k in sorted(x):
        kl = k.lower()
        if any(t in kl for t in ("date", "time", "when", "push", "source", "pay", "default", "detect")):
            print(f"  {k}: {x[k]!r}"[:140])
    hp = x.get("holder_position") or {}
    print("  holder keys", list(hp))
    tr = x.get("trust_report") or {}
    print("  trust", tr)
