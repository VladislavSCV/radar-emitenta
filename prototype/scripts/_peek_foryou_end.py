import json
from pathlib import Path
for c in json.loads(Path("ui/cards.json").read_text(encoding="utf-8")):
    fy = c.get("for_you") or ""
    print(c.get("ticker"), "len", len(fy), "end", repr(fy[-40:]), "src", c.get("for_you_source"))
