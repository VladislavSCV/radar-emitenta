"""Поля для поста в Пульсе и промпта ассистента Т-Инвестиций."""
from __future__ import annotations

from urllib.parse import quote

from .card import Card

_LEVEL_TAG = {"red": "Срочно", "yellow": "Внимание", "info": "К сведению"}

_TICKER_FALLBACK = {
    "МГКЛ": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
    "МОСГОРЛОМБАРД": ("MGKL", "https://www.tbank.ru/invest/bonds/RU000A106MV2/"),
}


def instrument_url_for(issuer: str, instrument: str = "") -> str:
    key = (issuer or "").strip().upper()
    for name, (_t, url) in _TICKER_FALLBACK.items():
        if name in key:
            return url
    q = quote((instrument or issuer or "").strip())
    return f"https://www.tbank.ru/invest/bonds/?search={q}" if q else "https://www.tbank.ru/invest/"


def ticker_for(issuer: str, instrument: str = "") -> str:
    key = (issuer or "").strip().upper()
    for name, (ticker, _url) in _TICKER_FALLBACK.items():
        if name in key:
            return ticker
    raw = (instrument or issuer or "BOND").strip()
    return raw.split()[0][:12].upper() or "BOND"


def assistant_prompt(card: Card) -> str:
    tag = _LEVEL_TAG.get(card.level, "К сведению")
    quote = (card.quote or "").strip()
    quote_line = f'Вот дословная цитата из сообщения эмитента: «{quote}».' if quote else (
        "Дословной проверенной цитаты нет — опирайся только на открытый документ по ссылке."
    )
    src = card.source_url or "ссылка на документ не указана"
    paper = card.instrument_name or card.issuer_name or "облигации эмитента"
    return (
        f"По бумаге {paper} ({card.issuer_name}) пришло событие уровня «{tag}»: "
        f"{card.headline or card.what_happened or card.event_type}. "
        f"{quote_line} "
        f"Источник: {src}. "
        "Объясни простыми словами, что произошло, какие сроки важны и на что смотреть держателю. "
        "Не давай торговых советов и не говори, покупать или продавать."
    )


def decide_affects(card: Card) -> bool:
    """Пуш только если факт проверен и событие реально касается держателя."""
    if not card.verified:
        return False
    if card.event_type in (None, "none"):
        return False
    return card.level in {"red", "yellow"}


def push_copy(card: Card) -> tuple[str, str]:
    """Короткий пуш: бумага + суть + зачем открыть."""
    ticker = card.ticker or ticker_for(card.issuer_name, card.instrument_name)
    tag = _LEVEL_TAG.get(card.level, "К сведению")
    title = f"Радар · ${ticker} · {tag}"
    pithy = (card.headline or card.what_happened or "Новое событие по бумаге из Избранного").strip()
    if len(pithy) > 90:
        pithy = pithy[:87] + "…"
    body = f"{pithy} Открыть пост — цитата и что смотреть дальше."
    return title, body


def enrich_pulse_fields(card: Card) -> Card:
    card.ticker = ticker_for(card.issuer_name, card.instrument_name)
    if not card.instrument_url:
        card.instrument_url = instrument_url_for(card.issuer_name, card.instrument_name)
    card.assistant_prompt = assistant_prompt(card)
    card.level_label = _LEVEL_TAG.get(card.level, "К сведению")
    card.affects = decide_affects(card)
    title, body = push_copy(card)
    card.push_title = title
    card.push_body = body
    return card
