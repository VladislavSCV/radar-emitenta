"""Сборка карточки события: клиент предлагает, код проверяет."""
import hashlib
import json
from dataclasses import dataclass, field, asdict
from .fabrication import check_fabrications
from .levels import classify_level, extract_deadline
from .llm import LLMClient
from .quote import verify_quote
from .retro import reaction_text as _reaction_text


def text_sha256(text: str) -> str:
    """SHA-256 исходного текста — для аудита «по карточке достаётся документ»."""
    return hashlib.sha256((text or "").encode("utf-8")).hexdigest()


_IMPACT = {
    "red": {"direction": "negative",
            "text": "По документу есть проблемы с выплатой или обязательствами. Имеет смысл открыть бумагу и спокойно разобраться."},
    "yellow": {"direction": "neutral",
               "text": "Это не обязательно «беда», но повод глянуть бумагу в приложении."},
    "info": {"direction": "neutral",
             "text": "Просто новость по вашей бумаге — срочно ничего делать не нужно."},
}
# Ретро-факт берётся из data/retro_cases.json (см. radar.retro), не хардкодится.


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
    source_text: str = ""
    position_text: str = (
        "Данных о вашей позиции у нас нет: сопоставление с «Избранным» делает Т-Банк."
    )
    impact: dict | None = None
    reaction_text: dict | None = None
    price_series: dict | None = None
    ticker: str = ""
    instrument_url: str = ""
    assistant_prompt: str = ""
    level_label: str = ""
    affects: bool = False
    push_title: str = ""
    push_body: str = ""
    last_price: str = ""
    price_change: str = ""
    post_facts: list = field(default_factory=list)
    post_links: list = field(default_factory=list)
    post_motivators: list = field(default_factory=list)
    holder_position: dict | None = None
    for_you: str = ""
    for_you_source: str = ""  # llm | rules
    # Дополнительная «идея»/гипотеза от модели — НЕ проверенный факт и НЕ совет.
    # Показывается отдельным блоком, помеченным как гипотеза, чтобы не смешивать
    # с фактами, сверенными кодом (цитата из источника).
    ai_idea: str = ""
    ai_idea_source: str = ""  # llm | rules
    agent_assessment: dict | None = None
    signal_story: list = field(default_factory=list)
    my_signals: dict | None = None
    event_thread: dict | None = None
    trust_report: dict | None = None
    assistant_suggestions: list = field(default_factory=list)
    # Поясняющий пост: что / причина / сроки / контекст. Только проверенные факты.
    explain: dict | None = None
    # Происхождение сигнала: "" | "real_document" | "api_execution_code" | "demo_corpus".
    # Нужно, чтобы не выдавать сигнал из кода исполнения API за цитату из документа.
    evidence: str = ""
    # SHA-256 исходного текста (source_text): аудит «документ за карточкой».
    sha256: str = ""

    def to_json(self) -> str:
        return json.dumps(asdict(self), ensure_ascii=False, indent=2)


def build_card(text: str, client: LLMClient, source_url: str = "",
               source_date: str = "", issuer_name: str = "",
               instrument_name: str = "") -> Card:
    ext = client.extract(text)
    card = Card(source_url=source_url, source_date=source_date,
                issuer_name=issuer_name or ext.issuer_name,
                instrument_name=instrument_name or ext.instrument_name,
                unknown=list(ext.unknown), deadline=extract_deadline(text),
                source_text=text, sha256=text_sha256(text))
    if ext.event_type == "none":
        card.event_type = "none"
        card.warnings.append("важного события нет: push не нужен")
        return card
    if ext.error or not ext.event_type:
        card.warnings.append(f"событие не извлечено: {ext.error or 'нет типа'}")
        return card  # нет события, нет факта; verified=False
    card.event_type = ext.event_type
    card.level = classify_level(ext.event_type)
    card.headline = ext.headline
    card.what_happened = ext.what_happened
    card.impact = dict(_IMPACT[card.level])
    if card.event_type in {"payment_default", "payment_delay", "technical_default"}:
        card.reaction_text = _reaction_text()
    qr = verify_quote(ext.quote, text)
    if qr.ok:
        card.quote = ext.quote
        card.quote_position = {"start": qr.start, "end": qr.end}
    else:
        card.warnings.append(f"цитата отклонена: {qr.reason}")
    issues = check_fabrications(
        f"{ext.headline} {ext.what_happened}", text,
        event_type=ext.event_type, issuer=card.issuer_name,
    )
    card.warnings += [f"объяснение не проверено: {i}" for i in issues]
    card.verified = qr.ok and not issues
    return card
