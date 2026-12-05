"""Живой запасной «центр событий»: GetBondEvents песочницы T-Invest → Message."""
from __future__ import annotations

from ..corpus import Message
from ..dates import pick_event_datetime
from ..tinvest import BondEvent, market_client


def _event_text(hit_name: str, ev: BondEvent) -> str:
    lines = [
        "Источник: статус выплаты / событие выпуска в API T-Invest (GetBondEvents). "
        "Это не текст сообщения центра раскрытия e-disclosure.",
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
    note_l = (ev.note or "").lower()
    code = (ev.execution or "").upper()
    # если в note уже просрочка/отказ — не затираем это фразой «исполнил»
    distress = any(w in note_l for w in (
        "просроч", "не исполн", "отказал", "дефолт", "задерж",
    ))
    if code == "TD" or (distress and "просроч" in note_l):
        lines.append("Задержка выплаты купонного дохода / просрочка обязательств.")
    elif code == "D":
        lines.append("Эмитент не исполнил обязательство по выплате.")
    elif "CALL" in (ev.event_type or "").upper():
        lines.append("По облигации объявлена оферта.")
        if distress:
            lines.append(
                "Основание оферты связано с просрочкой или неисполнением обязательств эмитента "
                "по другим облигациям."
            )
    elif code == "E" and not distress:
        lines.append("Эмитент исполнил обязательство по выплате купонного дохода в полном объёме.")
    return "\n".join(lines)


def events_to_messages(hit_name: str, events: list[BondEvent],
                       source_prefix: str = "tinvest://bond-event") -> list[Message]:
    out: list[Message] = []
    for i, ev in enumerate(events):
        text = _event_text(hit_name, ev)
        # полное время из API (не [:10]); приоритет: реальное исполнение → дефолт → график
        published = pick_event_datetime(ev.real_pay_date, ev.default_date, ev.pay_date)
        out.append(Message(
            issuer=hit_name,
            published_at=published,
            source_url=f"{source_prefix}/{ev.instrument_id}/{i}",
            text=text,
            index=len(out),
            source_kind="api",
        ))
    return out


def pull_bond_event_messages(env: dict, query: str, limit: int = 15) -> list[Message]:
    client = market_client(env)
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
