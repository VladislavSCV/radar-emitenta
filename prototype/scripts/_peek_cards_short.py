import json
from pathlib import Path

c = json.loads(Path("ui/cards.json").read_text(encoding="utf-8"))
print("n=", len(c))
for x in c[:8]:
    h = (x.get("headline") or x.get("push_title") or "")[:70]
    print(x.get("ticker"), x.get("level"), h)
