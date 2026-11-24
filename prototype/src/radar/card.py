"""Сборка карточки события: клиент предлагает, код проверяет."""
import json
from dataclasses import dataclass, field, asdict
from .fabrication import check_fabrications
from .levels import classify_level, extract_deadline
from .llm import LLMClient
from .quote import verify_quote


@dataclass
class Card:
    issuer_name: str = ""
    instrument_name: str = ""
    level: str = "info"
    event_type: str | None = None
    headline: str = ""
    what_happened: str = ""
    quote: str = ""
    quote_position: dict | None = None
    source_url: str = ""
    source_date: str = ""
    unknown: list[str] = field(default_factory=list)
    deadline: str | None = None
    verified: bool = False
    warnings: list[str] = field(default_factory=list)

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)


def build_card(text: str, client: LLMClient, source_url: str = "",
               source_date: str = "") -> Card:
    ext = client.extract(text)
    card = Card(source_url=source_url, source_date=source_date,
                issuer_name=ext.issuer_name, instrument_name=ext.instrument_name,
                unknown=list(ext.unknown), deadline=extract_deadline(text))
    if ext.error or not ext.event_type:
        card.warnings.append(f"событие не извлечено: {ext.error or 'нет типа'}")
        return card  # нет события, нет факта; verified=False
    card.event_type = ext.event_type
    card.level = classify_level(ext.event_type)
    card.headline = ext.headline
    card.what_happened = ext.what_happened
    qr = verify_quote(ext.quote, text)
    if qr.ok:
        card.quote = ext.quote
        card.quote_position = {"start": qr.start, "end": qr.end}
    else:
        card.warnings.append(f"цитата отклонена: {qr.reason}")
    issues = check_fabrications(f"{ext.headline} {ext.what_happened}", text)
    card.warnings += [f"объяснение не проверено: {i}" for i in issues]
    card.verified = qr.ok and not issues
    return card
