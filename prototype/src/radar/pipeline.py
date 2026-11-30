"""Конвейер: сообщения → карточки → замер качества."""
from __future__ import annotations

from collections import Counter
from dataclasses import asdict
from pathlib import Path

from .card import Card, build_card
from .corpus import Message, load_corpus, load_env
from .llm import LLMClient, choose_client
from .pulse import enrich_pulse_fields, stamp_journal

ROOT = Path(__file__).resolve().parents[2]


def process_messages(messages: list[Message], client: LLMClient) -> list[Card]:
    cards = []
    for m in messages:
        cards.append(build_card(
            m.text, client,
            source_url=m.source_url,
            source_date=m.published_at,
            issuer_name=m.issuer,
        ))
    return cards


def evaluate(cards: list[Card]) -> dict:
    n = len(cards)
    verified = sum(1 for c in cards if c.verified)
    with_quote = sum(1 for c in cards if c.quote)
    fabric = sum(1 for c in cards if any("объяснение не проверено" in w for w in c.warnings))
    types = Counter(c.event_type or "null" for c in cards)
    quote_rate = (verified / n) if n else 0.0
    return {
        "n": n,
        "verified": verified,
        "with_quote": with_quote,
        "quote_rate": round(quote_rate, 4),
        "quote_rate_pct": round(quote_rate * 100, 1),
        "fabrication_flags": fabric,
        "target_quote_rate": 0.90,
        "target_fabrications": 0,
        "quote_ok": quote_rate >= 0.90 if n else False,
        "fabric_ok": fabric == 0,
        "by_type": dict(types),
        "levels": dict(Counter(c.level for c in cards)),
    }


def default_input() -> Path:
    real = ROOT / "data" / "e_disclosure_texts.txt"
    messages = load_corpus(real) if real.is_file() else []
    if messages:
        return real
    return ROOT / "data" / "synthetic_corpus.txt"


def run(input_path: Path | None = None, client: LLMClient | None = None,
        env: dict | None = None, enrich: bool = False) -> tuple[list[Card], dict, Path]:
    path = input_path or default_input()
    env = env if env is not None else load_env(ROOT / ".env")
    client = client or choose_client(env)
    messages = load_corpus(path)
    cards = process_messages(messages, client)
    if enrich:
        from .enrich import enrich_cards
        cards = enrich_cards(cards, env)
    cards = [enrich_pulse_fields(c, client=client) for c in cards]
    stamp_journal(cards)
    return cards, evaluate(cards), path


def cards_to_dicts(cards: list[Card]) -> list[dict]:
    return [asdict(c) for c in cards]
