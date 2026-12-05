#!/usr/bin/env python3
import json
import urllib.request

url = "https://t-invest-radar.duckdns.org/cards.json"
with urllib.request.urlopen(url, timeout=30) as resp:
    data = json.load(resp)

cards = data["cards"] if isinstance(data, dict) else data
card = next(x for x in cards if (x.get("ticker") or "").upper() == "CNRU")
explain = card.get("explain") or {}
cause = explain.get("cause") if isinstance(explain.get("cause"), dict) else {}
what = explain.get("what") if isinstance(explain.get("what"), dict) else {}
print("cause_kind", explain.get("cause_kind") or cause.get("kind"))
print("what", what.get("headline") or what.get("text") or explain.get("what"))
print("cause", cause.get("text") or explain.get("cause"))
print("dates", len(explain.get("dates") or []))
print("links", [l.get("label") for l in (explain.get("links") or [])])
for line in explain.get("context") or []:
    print("ctx:", line)
print("headline", card.get("headline"))
print("quote", card.get("quote"))
