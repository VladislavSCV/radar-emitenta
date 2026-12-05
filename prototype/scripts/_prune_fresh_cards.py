#!/usr/bin/env python3
"""Оставить в cards.json только свежие карточки (цена + эмитент). Без секретов."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.telegram_demo import fresh_cards  # noqa: E402


def main(path: Path) -> int:
    raw = json.loads(path.read_text(encoding="utf-8"))
    rows = raw if isinstance(raw, list) else raw.get("cards") or []
    kept = fresh_cards(rows)
    path.write_text(json.dumps(kept, ensure_ascii=False, indent=2), encoding="utf-8")
    print("before", len(rows), "after", len(kept))
    for c in kept:
        print(c.get("ticker"), c.get("event_type"), c.get("source_date"), (c.get("headline") or "")[:50])
    return 0


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "ui" / "cards.json"
    raise SystemExit(main(target))
