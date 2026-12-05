#!/usr/bin/env python3
"""Пересобрать CNRU в ui/cards.json без секретов."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from dataclasses import asdict

from radar.shares import build_share_card
from radar.tinvest import ShareDividend


def main() -> int:
    path = ROOT / "ui" / "cards.json"
    cards = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(cards, list):
        return 1
    # Актуальные цифры с публичной ленты / последнего прогона.
    card = build_share_card(
        name="Циан",
        ticker="CNRU",
        instrument_id="cnru",
        day="2026-11-30",
        prev_day="2026-11-27",
        prev=806.80,
        last=778.80,
        pct=-3.47,
        dividends=[
            ShareDividend(
                amount=33.0,
                currency="rub",
                payment_date="2026-12-14T00:00:00Z",
                declared_date="2026-11-28T00:00:00Z",
                last_buy_date="2026-11-27T00:00:00Z",
                record_date="2026-11-30T00:00:00Z",
                dividend_type="Regular Cash",
                close_price=None,
                yield_value=None,
            )
        ],
    )
    if card is None:
        print("NO_CARD")
        return 2
    data = asdict(card)
    kept = [c for c in cards if (c.get("ticker") or "").upper() != "CNRU"]
    kept.insert(0, data)
    path.write_text(json.dumps(kept, ensure_ascii=False, indent=2), encoding="utf-8")
    ex = data.get("explain") or {}
    aa = data.get("agent_assessment") or {}
    print("CAUSE_KIND", ex.get("cause_kind"))
    print("WHAT", (ex.get("what") or "")[:180])
    print("CAUSE", (ex.get("cause") or "")[:220])
    print("NEXT", (ex.get("next_step") or "")[:220])
    print("FIRST", (aa.get("first_step") or "")[:180])
    print("AGENT_NEXT", (aa.get("next_step") or "")[:180])
    print("WROTE", path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
