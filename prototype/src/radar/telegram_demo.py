"""Команды бота /demo и /signal. Демо не выдаётся за живое раскрытие."""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from .freshness import bond_event_fresh, disclosure_fresh, parse_day, share_day_fresh
from .notify import card_open_url, push_text, send_telegram

DEMO_URL = "demo://signal"


def fresh_cards(cards: list[dict], today=None) -> list[dict]:
    kept = []
    for card in cards:
        url = str(card.get("source_url") or "")
        if url.startswith("demo://"):
            continue
        if card.get("event_type") in (None, "none", "demo"):
            continue
        if card.get("level") not in {"red", "yellow"}:
            continue
        day = parse_day(card.get("source_date"))
        if card.get("event_type") == "price_move":
            if share_day_fresh(day, today):
                kept.append(card)
            continue
        if (
            "e-disclosure.ru" in url.lower()
            or url.startswith("nsd://")
            or "nsd.ru" in url.lower()
            or "nsddata.ru" in url.lower()
        ):
            if disclosure_fresh(card.get("source_date"), today):
                kept.append(card)
            continue
        if url.startswith("cbonds://"):
            # живые даты — как bond event; stale demo-карточки уже отфильтрованы в watch
            if bond_event_fresh(
                pay_date=card.get("source_date"),
                default_date=card.get("source_date"),
                today=today,
                unseen=True,
            ) or card.get("event_type") in {
                "payment_default",
                "technical_default",
                "covenant_breach",
                "payment_delay",
            }:
                kept.append(card)
            continue
        if bond_event_fresh(pay_date=card.get("source_date"), today=today, unseen=False):
            kept.append(card)
    return kept


def demo_card(ticker: str = "AFLT", name: str = "Аэрофлот") -> dict:
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    return {
        "ticker": ticker,
        "instrument_name": name,
        "issuer_name": name,
        "level": "yellow",
        "level_label": "Внимание",
        "event_type": "demo",
        "headline": "Демо-показ",
        "what_happened": "Это учебный сигнал, чтобы показать переход из Telegram в разбор. Не сообщение эмитента.",
        "quote": "Демо-показ: так выглядит разбор после нажатия на уведомление.",
        "verified": True,
        "affects": True,
        "source_url": DEMO_URL,
        "source_date": today,
        "for_you": f"{name} открыта для показа. Позиции и суммы здесь не считаются. Это не живое событие.",
        "for_you_source": "rules",
        "instrument_url": f"https://www.tbank.ru/invest/stocks/{ticker}/",
        "agent_assessment": {
            "summary": "Демо-показ. Решение остаётся за вами.",
            "first_step": "Откройте бумагу и убедитесь, что это учебный сигнал, а не новое раскрытие.",
        },
        "holder_position": {
            "in_favorites": True,
            "in_portfolio": False,
            "paper": name,
            "ticker": ticker,
        },
    }


def ensure_demo_card(cards_path: Path, ticker: str = "AFLT", name: str = "Аэрофлот") -> dict:
    cards = []
    if cards_path.is_file():
        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            cards = [c for c in loaded if not str(c.get("source_url") or "").startswith("demo://")]
    card = demo_card(ticker, name)
    cards.insert(0, card)
    cards_path.write_text(json.dumps(cards, ensure_ascii=False, indent=2), encoding="utf-8")
    return card


def demo_push(cards: list[dict], site: str) -> tuple[dict, str, str]:
    """Живая свежая карточка, иначе явно помеченный демо-показ."""
    fresh = fresh_cards(cards)
    if fresh:
        card = fresh[0]
        name = card.get("instrument_name") or card.get("issuer_name") or card.get("ticker") or "бумага"
        text = push_text(name, card.get("headline") or "сигнал", card.get("quote") or "")
        ticker = card.get("ticker") or name
        return card, text, card_open_url(site, ticker)
    card = demo_card()
    text = (
        "Радар эмитента\n"
        "Демо-показ\n"
        "Это не живое раскрытие и не свежая свеча.\n"
        f"«{card['quote']}»"
    )
    return card, text, card_open_url(site, card["ticker"])


def send_demo(env: dict, cards_path: Path) -> dict:
    site = (env.get("PUBLIC_BASE_URL") or "https://t-invest-radar.duckdns.org").rstrip("/")
    cards = []
    if cards_path.is_file():
        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            cards = loaded
    card, text, url = demo_push(cards, site)
    if str(card.get("source_url") or "").startswith("demo://"):
        ensure_demo_card(cards_path, card.get("ticker") or "AFLT", card.get("instrument_name") or "Аэрофлот")
        _publish_cards(cards_path)
    result = send_telegram(env, text, button_url=url)
    result["ticker"] = card.get("ticker")
    result["demo"] = str(card.get("source_url") or "").startswith("demo://")
    result["open_url"] = url
    return result


def _publish_cards(cards_path: Path) -> None:
    import os
    import subprocess
    if os.environ.get("RADAR_PUBLISH") != "1":
        return
    subprocess.run(
        ["scp", "-o", "BatchMode=yes", str(cards_path),
         "root@201.51.28.119:/opt/radar/ui/cards.json"],
        check=False,
    )


def command_name(text: str) -> str:
    token = (text or "").strip().split()
    if not token:
        return ""
    return token[0].split("@", 1)[0].lower()
