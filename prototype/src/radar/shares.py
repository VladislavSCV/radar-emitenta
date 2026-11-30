"""Акции из избранного: сигнал только по двум последним дневным закрытиям."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .card import Card
from .freshness import parse_day, share_day_fresh
from .notify import card_open_url, push_text, send_telegram
from .pulse import enrich_pulse_fields
from .quote import verify_quote
from .tinvest import SandboxClient


def rounded_move(prev: float, last: float) -> float:
    if not prev:
        return 0.0
    return round((last - prev) / prev * 100, 2)


def share_level(pct: float) -> str | None:
    """Акция. None — тише порога. red при −5% и ниже, yellow от ±3%."""
    if pct <= -5:
        return "red"
    if pct <= -3 or pct >= 3:
        return "yellow"
    return None


def fx_level(pct: float) -> str | None:
    """Валюта. Дневной ход меньше, чем у акции: red от −2%, yellow от ±1%."""
    if pct <= -2:
        return "red"
    if pct <= -1 or pct >= 1:
        return "yellow"
    return None


def price_level(pct: float, market: str) -> str | None:
    if market == "fx":
        return fx_level(pct)
    return share_level(pct)


def fmt_px(value: float) -> str:
    if abs(value) >= 1:
        return f"{value:.2f}"
    return f"{value:.4f}"


def share_fingerprint(ticker: str, day: str, pct: float) -> str:
    return f"share|{ticker}|{day}|{pct:.2f}"


def price_sentence(prev: float, last: float, pct: float) -> str:
    return (
        f"Цена изменилась с {fmt_px(prev)} до {fmt_px(last)}, "
        f"изменение {pct:+.2f}%."
    )


def candle_source_text(name: str, ticker: str, day: str, prev: float, last: float, pct: float) -> str:
    sentence = price_sentence(prev, last, pct)
    return (
        f"Бумага: {name} ({ticker}).\n"
        f"Источник: дневные свечи T-Invest, не центр раскрытия.\n"
        f"Дата последней свечи: {day}.\n"
        f"Предыдущее закрытие: {fmt_px(prev)}.\n"
        f"Последнее закрытие: {fmt_px(last)}.\n"
        f"{sentence}"
    )


def favorite_markets(port: dict | None) -> list[tuple[dict[str, Any], str]]:
    """Акции и валюты из избранного. Фонды не берём."""
    out: list[tuple[dict[str, Any], str]] = []
    seen: set[str] = set()
    for row in (port or {}).get("favorites") or []:
        kind = str(row.get("instrument_type") or "").upper()
        if "CURRENCY" in kind:
            market = "fx"
        elif "SHARE" in kind:
            market = "share"
        else:
            continue
        ticker = str(row.get("ticker") or "").strip()
        if not ticker or ticker.upper() in seen:
            continue
        seen.add(ticker.upper())
        out.append((row, market))
    return out


def favorite_shares(port: dict | None) -> list[dict[str, Any]]:
    return [row for row, market in favorite_markets(port) if market == "share"]


def build_share_card(
    *,
    name: str,
    ticker: str,
    instrument_id: str,
    day: str,
    prev: float,
    last: float,
    pct: float,
    market: str = "share",
) -> Card | None:
    level = price_level(pct, market)
    if level is None:
        return None
    source = candle_source_text(name, ticker, day, prev, last, pct)
    quote = price_sentence(prev, last, pct)
    checked = verify_quote(quote, source)
    if not checked.ok:
        return None
    direction = "снизилась" if pct < 0 else "выросла"
    headline = f"Цена {direction} на {abs(pct):.2f}%"
    card = Card(
        issuer_name=name,
        instrument_name=name,
        ticker=ticker,
        level=level,
        level_label="Важно" if level == "red" else "Внимание",
        event_type="price_move",
        headline=headline,
        what_happened=(
            f"{quote} Это движение двух дневных закрытий T-Invest, не сообщение эмитента."
        ),
        quote=quote,
        quote_position={"start": checked.start, "end": checked.end},
        source_url=f"tinvest://candle/{instrument_id}",
        source_date=day,
        source_text=source,
        verified=True,
        affects=True,
        last_price=fmt_px(last),
        instrument_url=(
            f"https://www.tbank.ru/invest/currencies/{ticker}/"
            if market == "fx"
            else f"https://www.tbank.ru/invest/stocks/{ticker}/"
        ),
        unknown=["Причина движения цены в свечах не указана"],
    )
    card = enrich_pulse_fields(card, client=None)
    card.holder_position = {
        "in_favorites": True,
        "in_portfolio": False,
        "paper": name,
        "ticker": ticker,
        "last_price": card.last_price,
        "position_source": "mcp",
    }
    card.position_text = f"В Избранном: {name}. Позиции нет — суммы не показываем."
    card.for_you = (
        f"{name} ({ticker}) есть в Избранном. Позиции нет — суммы не показываем. "
        f"{quote} Это не совет покупать или продавать."
    )
    card.for_you_source = "rules"
    card.level = level
    card.verified = True
    return card


def resolve_share(client: SandboxClient, ticker: str, market: str = "share"):
    hits = client.find_instruments(ticker, bonds_only=False)
    want = ticker.upper()
    needle = "CURRENCY" if market == "fx" else "SHARE"
    for hit in hits:
        if (hit.ticker or "").upper() == want and needle in (hit.instrument_type or "").upper():
            return hit
    for hit in hits:
        if (hit.ticker or "").upper() == want:
            return hit
    return None


def _telegram_ready(env: dict) -> bool:
    return bool((env.get("TELEGRAM_BOT_TOKEN") or "").strip() and (env.get("TELEGRAM_CHAT_ID") or "").strip())


def notify_share(env: dict, store, fingerprint: str, card: Card) -> dict:
    name = card.instrument_name or card.ticker or "акция"
    url = card_open_url(
        (env.get("PUBLIC_BASE_URL") or "https://t-invest-radar.duckdns.org").rstrip("/"),
        card.ticker or name,
    )
    if store.notice_sent(fingerprint, "telegram"):
        return {"paper": name, "ok": False, "skipped": "уже отправлено", "open_url": url}
    if not _telegram_ready(env):
        return {
            "paper": name,
            "ok": False,
            "skipped": "нет TELEGRAM_BOT_TOKEN или TELEGRAM_CHAT_ID",
            "open_url": url,
        }
    text = push_text(name, card.headline or "движение цены", card.quote or "")
    result = send_telegram(env, text, button_url=url)
    if result.get("ok"):
        store.mark_notice(fingerprint, "telegram")
    result["paper"] = name
    result["open_url"] = url
    return result


def scan_shares(client: SandboxClient, port: dict, store, env: dict) -> dict[str, Any]:
    """Акции (±3%) и валюты (±1%) из избранного. Тише порога в ленту не пишем."""
    checked = 0
    alerts: list[Card] = []
    notes: list[dict[str, Any]] = []
    telegram: list[dict] = []
    errors: list[str] = []
    for row, market in favorite_markets(port):
        ticker = str(row.get("ticker") or "")
        name = str(row.get("name") or ticker)
        try:
            hit = resolve_share(client, ticker, market)
        except Exception as exc:
            errors.append(f"{ticker}: {exc}")
            continue
        if hit is None:
            errors.append(f"{ticker}: инструмент не найден")
            continue
        instrument_id = hit.uid or hit.figi
        if not instrument_id:
            errors.append(f"{ticker}: нет uid")
            continue
        try:
            candles = client.get_daily_candles(instrument_id, days=15)
        except Exception as exc:
            errors.append(f"{ticker}: {exc}")
            continue
        if len(candles) < 2:
            errors.append(f"{ticker}: мало свечей")
            continue
        day, last = candles[-1]
        _prev_day, prev = candles[-2]
        checked += 1
        pct = rounded_move(prev, last)
        level = price_level(pct, market)
        fp = f"{market}|{ticker}|{day}|{pct:.2f}"
        seen_id = f"{market}:{ticker}"
        previous = store.get_seen(seen_id)
        prev_fp = None if previous is None else previous.get("fingerprint")
        if not prev_fp:
            outcome = "baseline"
        elif prev_fp == fp:
            outcome = "nothing_new"
        else:
            outcome = "new"
        store.upsert_seen(seen_id, name, fp, "alert" if level else "quiet")
        if level is None or not share_day_fresh(parse_day(day)):
            continue
        card = build_share_card(
            name=hit.name or name,
            ticker=hit.ticker or ticker,
            instrument_id=instrument_id,
            day=day,
            prev=prev,
            last=last,
            pct=pct,
            market=market,
        )
        if card is None:
            continue
        alerts.append(card)
        notes.append({
            "ticker": card.ticker,
            "name": card.instrument_name,
            "pct": pct,
            "level": level,
            "day": day,
            "market": market,
        })
        telegram.append(notify_share(env, store, fp, card))
    return {
        "checked": checked,
        "crossed": len(alerts),
        "alerts": alerts,
        "notes": notes,
        "telegram": telegram,
        "errors": errors,
    }


def merge_share_cards(alert_cards: list[Card], cards_path: Path, meta_path: Path, stats: dict) -> None:
    existing: list[dict] = []
    if cards_path.is_file():
        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            existing = loaded
    kept = [
        row for row in existing
        if not str(row.get("source_url") or "").startswith("tinvest://candle/")
        and row.get("event_type") != "price_move"
    ]
    payload = [*kept, *[asdict(card) for card in alert_cards]]
    payload.sort(key=lambda row: (
        0 if row.get("level") == "red" else 1 if row.get("level") == "yellow" else 2,
        str(row.get("ticker") or ""),
    ))
    cards_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    meta: dict = {}
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            meta = {}
    from datetime import datetime, timezone
    meta.update({
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "shares_monitored": stats.get("checked"),
        "shares_source": "REST MarketDataService/GetCandles CANDLE_INTERVAL_DAY",
        "shares_threshold_pct": 3,
        "shares_crossed": stats.get("crossed"),
        "share_alerts": stats.get("notes") or [],
        "shares_note": "Акции из избранного. Сигнал — два последних дневных закрытия T-Invest, не центр раскрытия.",
    })
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")
