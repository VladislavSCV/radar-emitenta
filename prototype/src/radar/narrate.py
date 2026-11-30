"""Текст карточки и реплики под ситуацию. Цитату и суммы модель не имеет права менять."""
from __future__ import annotations

import json
import re
from typing import Any

from .card import Card

_BAD = ("покупай", "продавай", "рекомендую купить", "рекомендую продать")


def _parse_json(raw: str) -> dict | list | None:
    text = (raw or "").strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?", "", text).strip()
        text = re.sub(r"```$", "", text).strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        start = text.find("{")
        end = text.rfind("}")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                return None
        start = text.find("[")
        end = text.rfind("]")
        if start >= 0 and end > start:
            try:
                return json.loads(text[start:end + 1])
            except json.JSONDecodeError:
                return None
    return None


def _safe(text: str, *, allow_qty: bool) -> str:
    clean = " ".join((text or "").split())
    if not clean or any(b in clean.lower() for b in _BAD):
        return ""
    if not allow_qty and re.search(r"\d+\s*шт", clean.lower()):
        return ""
    return clean[:500]


def narrate(card: Card, client: Any) -> Card:
    if client is None or not hasattr(client, "complete"):
        return card
    held = bool((card.holder_position or {}).get("in_portfolio"))
    system = (
        "Ты пишешь текст карточки для клиента Т-Инвестиций. "
        "Опирайся только на переданные факты. Не выдумывай суммы, штуки и даты. "
        "Не советуй покупать или продавать. Верни только JSON: "
        '{"headline":"","what_happened":"","for_you":""}'
    )
    user = (
        f"Бумага: {card.instrument_name or card.issuer_name}\n"
        f"Тип: {card.event_type}\n"
        f"Уровень: {card.level}\n"
        f"Цитата, её нельзя переписывать: {card.quote}\n"
        f"Что уже известно: {card.what_happened}\n"
        f"Позиция: {'есть в портфеле' if held else 'в избранном или без позиции, суммы не называть'}\n"
    )
    raw = client.complete(system, user)
    obj = _parse_json(raw or "")
    if not isinstance(obj, dict):
        return card
    headline = _safe(str(obj.get("headline") or ""), allow_qty=held)
    happened = _safe(str(obj.get("what_happened") or ""), allow_qty=held)
    for_you = _safe(str(obj.get("for_you") or ""), allow_qty=held)
    if headline:
        card.headline = headline[:120]
    if happened:
        card.what_happened = happened
    if for_you:
        card.for_you = for_you
        card.for_you_source = "llm"
    return card


def draft_comments(card: Card, client: Any) -> list[dict[str, str]]:
    if client is None or not hasattr(client, "complete"):
        return []
    system = (
        "Напиши 3 короткие реплики держателей под разбором облигации. "
        "Только про эту ситуацию. Без сумм, без советов купить или продать. "
        "Верни JSON-массив из 3 объектов {\"author\":\"имя\",\"body\":\"текст\"}."
    )
    user = (
        f"Бумага: {card.instrument_name or card.issuer_name}\n"
        f"Заголовок: {card.headline}\n"
        f"Суть: {card.what_happened}\n"
        f"Цитата: {card.quote}\n"
    )
    obj = _parse_json(client.complete(system, user) or "")
    if not isinstance(obj, list):
        return []
    out = []
    for item in obj[:3]:
        if not isinstance(item, dict):
            continue
        author = _safe(str(item.get("author") or "Участник"), allow_qty=True)[:40] or "Участник"
        body = _safe(str(item.get("body") or ""), allow_qty=False)
        if body:
            out.append({"author": author, "body": body})
    return out
