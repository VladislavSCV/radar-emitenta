#!/usr/bin/env python3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from radar.sources.cbonds import CbondsClient

c = CbondsClient({})
ops = [
    "get_emissions",
    "get_flow",
    "get_calendar",
    "get_emitents",
    "get_stock_news",
    "get_news",
    "get_emission_default",
    "get_defaults",
    "get_tradings",
    "get_offers",
    "get_covenants",
    "get_emission_events",
    "get_events",
]
for op in ops:
    try:
        data = c._post(op, {"quantity": {"limit": 2, "offset": 0}})
        items = data.get("items") if isinstance(data, dict) else None
        n = len(items) if isinstance(items, list) else None
        sample = None
        if items and isinstance(items[0], dict):
            sample = list(items[0].keys())[:15]
        print(op, "OK", "n=", n, "fields=", sample)
        if items and isinstance(items[0], dict):
            print("  row0=", {k: items[0].get(k) for k in list(items[0])[:8]})
    except Exception as e:
        print(op, "ERR", e)
