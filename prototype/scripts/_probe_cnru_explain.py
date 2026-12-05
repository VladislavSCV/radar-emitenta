#!/usr/bin/env python3
"""Собрать карточку CNRU с дивидендным контекстом. Без печати секретов."""
from __future__ import annotations

import json
import sys
import urllib.request
from dataclasses import asdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.corpus import load_env
from radar.httpjson import ApiError
from radar.shares import build_share_card, rounded_move
from radar.tinvest import market_client

PUBLIC_CARDS = "https://t-invest-radar.duckdns.org/cards.json"


def _print_explain(card: dict) -> None:
    explain = card.get("explain") or {}
    print("CAUSE_KIND", explain.get("cause_kind"))
    cause = explain.get("cause") or ""
    if isinstance(cause, dict):
        cause = cause.get("text") or cause.get("kind") or ""
    print("CAUSE", str(cause)[:280])
    print("CONTEXT", explain.get("context"))
    print("DATES", explain.get("dates"))
    links = explain.get("links") or []
    print("LINKS", [L.get("url") for L in links if isinstance(L, dict)])


def _fallback_from_cards() -> int:
    """Если T-Invest недоступен локально — проверить уже собранную карточку."""
    sources: list[tuple[str, object]] = []
    local = ROOT / "ui" / "cards.json"
    if local.is_file():
        sources.append(("local", json.loads(local.read_text(encoding="utf-8"))))
    try:
        with urllib.request.urlopen(PUBLIC_CARDS, timeout=20) as resp:
            sources.append(("public", json.loads(resp.read().decode("utf-8"))))
    except Exception as exc:
        print("PUBLIC_FALLBACK_ERR", type(exc).__name__, str(exc)[:120])

    for label, payload in sources:
        rows = payload["cards"] if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            continue
        card = next((x for x in rows if (x.get("ticker") or "").upper() == "CNRU"), None)
        if not card:
            continue
        explain = card.get("explain") or {}
        if not explain.get("cause_kind") and not explain.get("what"):
            continue
        print("FALLBACK", label)
        print("CANDLE_FROM_CARD", card.get("headline"), card.get("quote"))
        _print_explain(card)
        print("WROTE", "unchanged", local)
        return 0
    print("CNRU_FALLBACK_MISS")
    return 1


def main() -> int:
    env = load_env(ROOT / ".env")
    client = market_client(env, timeout=45.0)
    try:
        hits = client.find_instruments("CNRU", bonds_only=False)
    except (ApiError, TimeoutError, OSError) as exc:
        print("LIVE_API_ERR", type(exc).__name__, str(exc)[:160])
        return _fallback_from_cards()
    hit = None
    for row in hits:
        if (row.ticker or "").upper() == "CNRU" and "SHARE" in (row.instrument_type or "").upper():
            hit = row
            break
    if hit is None:
        for row in hits:
            if (row.ticker or "").upper() == "CNRU":
                hit = row
                break
    if hit is None:
        print("CNRU_NOT_FOUND")
        return 1
    instrument_id = hit.uid or hit.figi
    try:
        candles = client.get_daily_candles(instrument_id, days=15)
        if len(candles) < 2:
            print("NO_CANDLES", len(candles))
            return _fallback_from_cards()
        day, last = candles[-1]
        prev_day, prev = candles[-2]
        pct = rounded_move(prev, last)
        dividends = client.get_dividends(
            figi=hit.figi or "",
            instrument_id=instrument_id,
            days_back=60,
            days_forward=60,
        )
    except (ApiError, TimeoutError, OSError) as exc:
        print("LIVE_MARKET_ERR", type(exc).__name__, str(exc)[:160])
        return _fallback_from_cards()
    print("CANDLE", day, prev_day, round(prev, 4), round(last, 4), pct)
    print("DIVIDENDS", len(dividends))
    for d in dividends[:5]:
        print(
            "DIV",
            (d.record_date or "")[:10],
            (d.last_buy_date or "")[:10],
            (d.payment_date or "")[:10],
            d.amount,
            d.currency,
        )
    # Без дивидендов из API не перетираем уже собранный dividend_gap на сайте/диске.
    if not dividends:
        print("LIVE_DIVIDENDS_MISS_USE_FALLBACK")
        return _fallback_from_cards()
    card = build_share_card(
        name=hit.name or "Циан",
        ticker=hit.ticker or "CNRU",
        instrument_id=instrument_id,
        day=day,
        prev_day=prev_day,
        prev=prev,
        last=last,
        pct=pct,
        dividends=dividends,
    )
    if card is None:
        print("NO_CARD_BELOW_THRESHOLD", pct)
        return 2
    data = asdict(card)
    cards_path = ROOT / "ui" / "cards.json"
    existing = []
    if cards_path.is_file():
        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            existing = loaded
    kept = [row for row in existing if (row.get("ticker") or "").upper() != "CNRU"]
    kept.insert(0, data)
    cards_path.write_text(json.dumps(kept, ensure_ascii=False, indent=2), encoding="utf-8")
    _print_explain(data)
    print("WROTE", cards_path)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
