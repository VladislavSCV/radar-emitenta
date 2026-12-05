#!/usr/bin/env python3
import json
import urllib.request

url = "https://t-invest-radar.duckdns.org/cards.json"
with urllib.request.urlopen(url, timeout=30) as resp:
    cards = json.load(resp)
if isinstance(cards, dict):
    cards = cards.get("cards") or []
print("n", len(cards))
for c in cards:
    print(
        c.get("ticker"),
        c.get("event_type"),
        c.get("level"),
        c.get("source_date"),
        (c.get("headline") or "")[:70],
    )
