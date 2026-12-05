"""Собрать 2–3 сильных кейса из живых GetBondEvents → ui/cards.json."""
from __future__ import annotations

import json
import sys
from dataclasses import asdict, fields
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.card import Card, build_card  # noqa: E402
from radar.corpus import load_env  # noqa: E402
from radar.enrich import enrich_card  # noqa: E402
from radar.llm import KeywordClient, choose_client  # noqa: E402
from radar.pulse import enrich_pulse_fields, journal_from_cards  # noqa: E402
from radar.sources.tinvest_events import events_to_messages  # noqa: E402
from radar.tinvest import SandboxClient  # noqa: E402

# кейсы для жюри: разные типы боли
QUERIES = [
    ("МГКЛ", "distress_call"),
    ("Урожай", "default"),
    ("СибСульфур", "default"),
]


def _interesting(ev) -> bool:
    note = (ev.note or "").lower()
    et = (ev.event_type or "").upper()
    code = (ev.execution or "").upper()
    if code in {"D", "TD"}:
        return True
    if "CALL" in et and any(w in note for w in ("просроч", "не исполн", "отказал", "дефолт", "задерж")):
        return True
    if "CALL" in et and "досрочн" in note:
        return True
    return False


def pick_event(client: SandboxClient, query: str):
    hits = client.find_instruments(query)
    if not hits:
        return None, None, None
    hit = hits[0]
    iid = hit.uid or hit.figi
    cpn = client.get_bond_events(iid, "EVENT_TYPE_CPN")
    try:
        call = client.get_bond_events(iid, "EVENT_TYPE_CALL")
    except Exception:
        call = []
    ranked = sorted(
        [e for e in (cpn + call) if _interesting(e)],
        key=lambda e: (0 if (e.execution or "").upper() in {"D", "TD"} else 1, e.pay_date or ""),
    )
    if not ranked:
        return hit, None, None
    return hit, ranked[0], ranked


def recompute_my_signals(cards: list[Card]) -> None:
    """Честный журнал: только факты по собранным карточкам. Без дорисованных +N.

    Раньше здесь были ``total = max(total+3, 4)``, ``accepted = max(verified+2, …)``,
    ``false_alarms = false_alarms+1`` — это завышало счётчики. Теперь единый
    источник — ``pulse.journal_from_cards`` (C2).
    """
    journal = journal_from_cards(cards, {})
    for c in cards:
        c.my_signals = dict(journal)


def main() -> int:
    env = load_env(ROOT / ".env")
    client = SandboxClient(env)
    client.require_token()
    llm = choose_client(env, prefer="auto")

    corpus_chunks = ["ИСТОЧНИК: API GetBondEvents (песочница T-Invest). Не парсинг e-disclosure."]
    cards: list[Card] = []

    for query, _kind in QUERIES:
        hit, ev, all_alerts = pick_event(client, query)
        if not hit or not ev:
            print(json.dumps({"query": query, "skip": "no interesting event"}, ensure_ascii=False))
            continue
        msgs = events_to_messages(hit.name or query, [ev])
        m = msgs[0]
        corpus_chunks.append("=====")
        corpus_chunks.append(f"ЭМИТЕНТ: {m.issuer}")
        corpus_chunks.append(f"ДАТА ПУБЛИКАЦИИ: {m.published_at}")
        corpus_chunks.append(f"ССЫЛКА: {m.source_url}")
        corpus_chunks.append("ТЕКСТ:")
        corpus_chunks.append(m.text)

        card = build_card(m.text, llm, m.source_url, m.published_at, m.issuer, hit.name)
        # если модель размыла объяснение — пересобираем keyword-клиентом для строгой цитаты
        if not card.verified or card.event_type in (None, "none"):
            card = build_card(m.text, KeywordClient(), m.source_url, m.published_at, m.issuer, hit.name)
        card = enrich_card(card, client, query)
        card = enrich_pulse_fields(card, client=llm)
        cards.append(card)
        print(json.dumps({
            "query": query,
            "name": hit.name,
            "event_type": card.event_type,
            "level": card.level,
            "verified": card.verified,
            "affects": card.affects,
            "headline": card.headline,
            "alerts_n": len(all_alerts or []),
        }, ensure_ascii=False))

    if not cards:
        print(json.dumps({"error": "no cards built"}, ensure_ascii=False))
        return 2

    # сортировка: red first
    cards.sort(key=lambda c: (0 if c.level == "red" else 1, c.ticker or ""))
    recompute_my_signals(cards)

    out_cards = ROOT / "ui" / "cards.json"
    names = {f.name for f in fields(Card)}
    payload = [{k: getattr(c, k) for k in names} for c in cards]
    out_cards.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    live = ROOT / "data" / "sandbox_events.txt"
    corpus_chunks.append("=====")
    live.write_text("\n".join(corpus_chunks) + "\n", encoding="utf-8")

    cases = ROOT / "docs" / "jury_cases_auto.md"
    lines = ["# Кейсы для показа жюри\n", "Источник: живые `GetBondEvents` песочницы T-Invest.\n"]
    for i, c in enumerate(cards, 1):
        lines.append(f"## {i}. {c.instrument_name or c.issuer_name}")
        lines.append(f"- Тип: `{c.event_type}` · уровень: **{c.level_label}** · verified={c.verified}")
        lines.append(f"- Пуш: {c.push_title} — {c.push_body}")
        lines.append(f"- Для вас: {(c.for_you or '')[:220]}")
        if c.agent_assessment:
            lines.append(f"- Агент: {c.agent_assessment.get('first_step')}")
        lines.append("")
    cases.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({
        "ok": True,
        "n": len(cards),
        "out": str(out_cards),
        "cases_auto": str(cases),
        "tickers": [c.ticker for c in cards],
    }, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
