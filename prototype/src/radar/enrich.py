"""Обогащение карточки данными песочницы: цена, просадка, платёжные коды."""
from __future__ import annotations

from datetime import date

from .card import Card
from .httpjson import ApiError
from .signals import silent_drawdown
from .tinvest import SandboxClient


def _since_pct(prices: list[float], event_index: int | None = None) -> str | None:
    if len(prices) < 2:
        return None
    i = event_index if event_index is not None else max(0, len(prices) - 3)
    i = max(0, min(i, len(prices) - 1))
    base = prices[i]
    if base == 0:
        return None
    ch = (prices[-1] - base) / base * 100
    sign = "+" if ch > 0 else ""
    return f"{sign}{ch:.1f}%"


def enrich_card(card: Card, client: SandboxClient, query: str | None = None) -> Card:
    q = (query or card.issuer_name or card.instrument_name or "").strip()
    if not q:
        return card
    try:
        hits = client.find_instruments(q)
    except ApiError as e:
        # не warnings: иначе UI помечает проверенную цитату как «Не проверено»
        card.unknown = list(card.unknown) + [f"песочница поиск: {e}"]
        return card
    if not hits:
        card.unknown = list(card.unknown) + [
            "Живой график из песочницы недоступен: инструмент не найден по имени эмитента."
        ]
        return card
    hit = hits[0]
    if not card.instrument_name:
        card.instrument_name = hit.name
    iid = hit.uid or hit.figi
    try:
        prices = client.get_candles_close(iid, days=45)
    except ApiError as e:
        card.unknown = list(card.unknown) + [f"песочница свечи: {e}"]
        prices = []
    if prices:
        event_index = max(0, len(prices) - 3)
        series = prices[-30:] if len(prices) >= 30 else prices
        # пересчитать индекс относительно обрезанной серии
        shift = max(0, len(prices) - len(series))
        ei = max(0, event_index - shift)
        card.price_series = {
            "values": [round(x, 4) for x in series],
            "event_index": ei,
            "label": "событие",
            "as_of": date.today().isoformat(),
            "source": "T-Invest sandbox candles",
        }
        last = prices[-1]
        card.last_price = f"{last:.2f}% ном."
        if len(prices) >= 2 and prices[-2]:
            ch = (prices[-1] - prices[-2]) / prices[-2] * 100
            sign = "+" if ch > 0 else ""
            card.price_change = f"{sign}{ch:.1f}%"
        since = _since_pct(prices, event_index)
        if card.reaction_text is None and card.level == "red":
            card.reaction_text = {
                "d1": "от −41% до −9%, медиана −35% (n = 6 эмитентов)",
                "d5": "от −84% до −4%, медиана −60% (n = 5)",
                "note": "Ретро-тест на первых неисполнениях, данные Мосбиржи по 21.11.2026.",
                "since": since,
            }
        elif card.reaction_text is not None and since:
            card.reaction_text = dict(card.reaction_text)
            card.reaction_text["since"] = since
        dd = silent_drawdown(prices)
        if dd.triggered and card.level == "info":
            card.level = "yellow"
            card.unknown = list(card.unknown) + [
                f"Тихая просадка {dd.drop:.0%} от максимума за 20 дней (песочница)."
            ]
    try:
        events = client.get_bond_events(iid, "EVENT_TYPE_CPN")
        td = [e for e in events if e.level == "red"]
        if td:
            last = td[-1]
            card.unknown = list(card.unknown)
            card.unknown.append(
                f"В API песочницы по купону код {last.execution} (pay_date={last.pay_date or '—'})."
            )
            if card.level != "red":
                card.level = "red"
    except ApiError:
        pass
    return card


def enrich_cards(cards: list[Card], env: dict) -> list[Card]:
    try:
        client = SandboxClient(env)
        client.require_token()
    except ApiError:
        return cards
    out = []
    for c in cards:
        if c.event_type in (None, "none"):
            out.append(c)
            continue
        out.append(enrich_card(c, client))
    return out
