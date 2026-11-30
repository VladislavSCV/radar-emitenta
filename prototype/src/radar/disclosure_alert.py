"""Алерт только из сообщения центра раскрытия. Цитата должна быть дословной."""
from __future__ import annotations

import json
from dataclasses import asdict
from pathlib import Path

from .card import Card, build_card
from .corpus import load_corpus
from .llm import KeywordClient
from .pulse import enrich_pulse_fields

ROOT = Path(__file__).resolve().parents[2]


def is_disclosure_url(url: str) -> bool:
    return "e-disclosure.ru" in (url or "").lower()


def load_disclosure_alert(path: Path | None = None) -> Card | None:
    """Последнее красное или жёлтое сообщение с проверенной цитатой."""
    path = path or (ROOT / "data" / "e_disclosure_texts.txt")
    if not path.is_file():
        return None
    client = KeywordClient()
    hits: list[Card] = []
    for message in load_corpus(path):
        if not is_disclosure_url(message.source_url):
            continue
        card = build_card(
            message.text,
            client,
            source_url=message.source_url,
            source_date=message.published_at,
            issuer_name=message.issuer,
            instrument_name=message.issuer,
        )
        card = enrich_pulse_fields(card, client=client)
        if card.verified and card.quote and card.level in {"red", "yellow"}:
            hits.append(card)
    if not hits:
        return None
    hits.sort(key=lambda card: card.source_date or "")
    return hits[-1]


def publish_alert_card(card: Card, cards_path: Path) -> None:
    """Ставит карточку раскрытия первой. Остальные карточки не удаляет."""
    existing: list[dict] = []
    if cards_path.is_file():
        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            existing = [row for row in loaded if row.get("source_url") != card.source_url]
    payload = [asdict(card), *existing]
    cards_path.parent.mkdir(parents=True, exist_ok=True)
    cards_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
