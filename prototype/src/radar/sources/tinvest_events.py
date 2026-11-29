"""Живой запасной «центр событий»: GetBondEvents песочницы T-Invest → Message."""
from __future__ import annotations

from ..corpus import Message
from ..tinvest import BondEvent, SandboxClient


def _event_text(hit_name: str, ev: BondEvent) -> str:
    lines = [
        f"Эмитент/выпуск: {hit_name}",
        f"Тип события API: {ev.event_type}",
        f"Признак исполнения: {ev.execution or 'не указан'}",
    ]
    if ev.pay_date:
        lines.append(f"Дата выплаты: {ev.pay_date}")
    if ev.real_pay_date:
        lines.append(f"Дата реального исполнения: {ev.real_pay_date}")
    if ev.default_date:
        lines.append(f"Дата дефолта: {ev.default_date}")
    if ev.note:
        lines.append(f"Примечание: {ev.note}")
    # фразы, которые ловит KeywordClient / понятны модели
    code = (ev.execution or "").upper()
    if code == "TD":
        lines.append("Задержка выплаты купонного дохода (код TD в API Т-Инвестиций).")
    elif code == "D":
        lines.append("Эмитент не исполнил обязательство по выплате (код D в API Т-Инвестиций).")
    elif code == "E":
        lines.append("Эмитент исполнил обязательство по выплате купонного дохода в полном объёме.")
    elif "CALL" in (ev.event_type or "").upper():
        lines.append("Сообщение об оферте по облигации (CALL в API Т-Инвестиций).")
    return "\n".join(lines)


def events_to_messages(hit_name: str, events: list[BondEvent],
                       source_prefix: str = "tinvest://bond-event") -> list[Message]:
    out: list[Message] = []
    for i, ev in enumerate(events):
        text = _event_text(hit_name, ev)
        out.append(Message(
            issuer=hit_name,
            published_at=(ev.pay_date or ev.default_date or "")[:10],
            source_url=f"{source_prefix}/{ev.instrument_id}/{i}",
            text=text,
            index=len(out),
        ))
    return out


def pull_bond_event_messages(env: dict, query: str, limit: int = 15) -> list[Message]:
    client = SandboxClient(env)
    hits = client.find_instruments(query)
    if not hits:
        return []
    hit = hits[0]
    iid = hit.uid or hit.figi
    name = hit.name or query
    cpn = client.get_bond_events(iid, "EVENT_TYPE_CPN")
    try:
        call = client.get_bond_events(iid, "EVENT_TYPE_CALL")
    except Exception:
        call = []
    # приоритет: тревожные, потом остальные
    ranked = sorted(
        cpn + call,
        key=lambda e: (0 if e.level == "red" else 1, e.pay_date or ""),
    )
    return events_to_messages(name, ranked[:limit])
