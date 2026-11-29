"""Дописать pulse-поля в ui/cards.json и выкинуть пустые события из ленты для демо."""
from __future__ import annotations

import json
import sys
from dataclasses import fields
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.card import Card  # noqa: E402
from radar.pulse import enrich_pulse_fields  # noqa: E402

PATH = ROOT / "ui" / "cards.json"


def main() -> int:
    raw = json.loads(PATH.read_text(encoding="utf-8"))
    names = {f.name for f in fields(Card)}
    out: list[dict] = []
    for d in raw:
        if d.get("event_type") in (None, "none", "null"):
            continue
        kwargs = {k: d[k] for k in names if k in d}
        card = enrich_pulse_fields(Card(**kwargs))
        # сохранить обогащение цены из исходного JSON
        if d.get("price_series"):
            card.price_series = d["price_series"]
        if d.get("instrument_name"):
            card.instrument_name = d["instrument_name"]
        if d.get("reaction_text"):
            card.reaction_text = d["reaction_text"]
        row = {k: getattr(card, k) for k in names}
        out.append(row)
    PATH.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({"n": len(out), "tickers": [c["ticker"] for c in out]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
