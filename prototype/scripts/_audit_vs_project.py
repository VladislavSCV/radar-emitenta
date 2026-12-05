#!/usr/bin/env python3
"""Сверка live cards / UI с фактами. Без секретов."""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
BASE = "https://t-invest-radar.duckdns.org"


def get(url: str) -> bytes:
    with urllib.request.urlopen(url, timeout=30) as resp:
        return resp.read()


def main() -> int:
    cards = json.loads(get(f"{BASE}/cards.json").decode("utf-8"))
    html = get(f"{BASE}/index.html").decode("utf-8", errors="replace")
    print("cards_n", len(cards))
    print("tickers", [c.get("ticker") for c in cards])
    print("types", sorted({c.get("event_type") for c in cards}))
    cnru = next((c for c in cards if (c.get("ticker") or "").upper() == "CNRU"), None)
    if cnru:
        ex = cnru.get("explain") or {}
        print("cnru_kind", ex.get("cause_kind"))
        print("cnru_has_what", bool(ex.get("what")))
        print("cnru_has_cause", bool(ex.get("cause")))
        print("cnru_dates", len(ex.get("dates") or []))
    for label in ("Спросить AI об этом", "Открыть бумагу", "Отправить промпт", "Купить", "Продать"):
        print("ui", label, html.count(label))
    corpus = ROOT / "data" / "e_disclosure_texts.txt"
    print("corpus_exists", corpus.is_file(), "bytes", corpus.stat().st_size if corpus.is_file() else 0)
    # learn
    try:
        learn = urllib.request.urlopen(f"{BASE}/learn.html", timeout=20)
        print("learn", learn.status)
    except Exception as exc:
        print("learn_err", type(exc).__name__)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
