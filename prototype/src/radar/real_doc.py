"""Реальный документ → карточка через настоящий `build_card`, без синтеза `_event_text`.

Один реальный текст (дословно скопированный со страницы, с открываемым `source_url`)
прогоняется по тому же конвейеру, что и боевой: ИИ/правила предлагают тип и цитату,
код проверяет дословное совпадение цитаты с этим текстом. Замеряем время
«документ в системе → verified card» и пишем отдельную ленту `ui/cards_real.json`
с тегом ``source: "real_document"`` (не смешиваем с демо-лентой).

Источник может быть СМИ (``source_kind=media``) — это честно помечается, чтобы
не выдавать публикацию за сообщение ЦРКИ/e-disclosure.
"""
from __future__ import annotations

import hashlib
import time
from dataclasses import asdict
from datetime import datetime, timezone
from pathlib import Path

from .card import Card, build_card
from .corpus import Message, load_corpus
from .llm import KeywordClient
from .pulse import enrich_pulse_fields
from .quote import verify_quote

ROOT = Path(__file__).resolve().parents[2]
REAL_DOCS = ROOT / "data" / "real_documents.txt"

_SOURCE_NOTE = (
    "Источник — публикация СМИ, не сообщение ЦРКИ/e-disclosure; "
    "текст и цитата приведены дословно со страницы по ссылке."
)


def load_real_messages(path: Path | None = None) -> list[Message]:
    """Читает реальные документы из корпуса (формат data/real_documents.txt)."""
    p = Path(path) if path else REAL_DOCS
    if not p.is_file():
        return []
    return load_corpus(p)


def select_document(path: Path | None = None, index: int = 0) -> Message:
    msgs = load_real_messages(path)
    if not msgs:
        raise ValueError(f"нет реальных документов в {path or REAL_DOCS}")
    return msgs[index]


def sha256_text(text: str) -> str:
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


def _note_source(card: Card, message: Message) -> None:
    """Честная пометка источника (СМИ/документ), не выдаём за ЦРКИ."""
    if (message.source_kind or "").lower() == "media":
        note = _SOURCE_NOTE
    else:
        note = "Источник — реальный документ; текст и цитата приведены дословно."
    if note not in card.unknown:
        card.unknown = [note, *(card.unknown or [])]


def ingest(message: Message, client=None) -> tuple[Card, dict]:
    """Собирает карточку из РЕАЛЬНОГО текста и замеряет время. Без синтеза текста."""
    client = client or KeywordClient()
    text = message.text
    t0_utc = datetime.now(timezone.utc)
    t0 = time.perf_counter()
    card = build_card(
        text,
        client,
        source_url=message.source_url,
        source_date=message.published_at,
        issuer_name=message.issuer,
        instrument_name=message.instrument or message.issuer,
    )
    _note_source(card, message)
    card = enrich_pulse_fields(card, client=client)
    t1 = time.perf_counter()
    t1_utc = datetime.now(timezone.utc)
    qr = verify_quote(card.quote, text)
    timing = {
        "t0_utc": t0_utc.isoformat(),
        "t1_utc": t1_utc.isoformat(),
        "delta_s": round(t1 - t0, 4),
        "source_url": message.source_url,
        "source_kind": message.source_kind or "document",
        "sha256": sha256_text(text),
        "verified": bool(card.verified),
        "quote_ok": bool(qr.ok),
        "event_type": card.event_type,
        "level": card.level,
    }
    return card, timing


def feed_record(card: Card, message: Message, timing: dict) -> dict:
    """Запись для ui/cards_real.json: тег real_document + провенанс и замер."""
    record = asdict(card)
    record["source"] = "real_document"
    record["source_kind"] = message.source_kind or "document"
    record["evidence"] = "real_document"
    record["sha256"] = timing["sha256"]
    record["ingest"] = timing
    return record
