"""Один прогон радара: портфель MCP, живые события, память, «нового нет»."""
from __future__ import annotations

import json
from dataclasses import fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .card import Card, build_card
from .freshness import bond_event_fresh
from .httpjson import ApiError
from .llm import KeywordClient, choose_client
from .narrate import draft_comments, narrate
from .notify import card_open_url, push_text, send_telegram
from .pipeline import ROOT
from .portfolio import load_cached_portfolio, sync_portfolio_mcp
from .pulse import bond_order_url, enrich_pulse_fields, push_copy, stamp_journal
from .sources.tinvest_events import events_to_messages
from .store import Store, open_store
from .tinvest import PROD_REST, BondEvent, SandboxClient, market_client

_DISTRESS = ("просроч", "не исполн", "дефолт", "отказ")


def observe(previous: str | None, fingerprint: str) -> str:
    """baseline — первый снимок, nothing_new — отпечаток тот же, new — изменился."""
    if not previous:
        return "baseline"
    if previous == fingerprint:
        return "nothing_new"
    return "new"


def cycle_outcome(parts: list[str]) -> str:
    if "new" in parts:
        return "new"
    if "baseline" in parts:
        return "baseline"
    return "nothing_new"


def is_alert(ev: BondEvent) -> bool:
    code = (ev.execution or "").upper()
    if ev.level == "red" or code in {"D", "TD"}:
        return True
    note = (ev.note or "").lower()
    return any(w in note for w in _DISTRESS)


def fingerprint(ev: BondEvent | None) -> str:
    if ev is None:
        return "empty"
    return "|".join([
        ev.event_type or "",
        ev.execution or "",
        ev.pay_date or "",
        ev.real_pay_date or "",
        ev.default_date or "",
        (ev.note or "")[:180],
    ])


def choose_event(events: list[BondEvent]) -> tuple[str, BondEvent | None]:
    alerts = [e for e in events if is_alert(e)]
    if alerts:
        alerts.sort(key=lambda e: e.pay_date or "")
        return "alert", alerts[-1]
    quiet = [e for e in events if e.pay_date or e.execution or e.note]
    if not quiet:
        return "empty", None
    quiet.sort(key=lambda e: e.pay_date or "")
    return "quiet", quiet[-1]


def bond_queries(port: dict | None) -> list[tuple[str, str]]:
    queries: list[tuple[str, str]] = []
    seen: set[str] = set()

    def add(name: str, iid: str) -> None:
        q = (name or "").strip()
        if not q:
            return
        key = q.upper()
        if key in seen:
            return
        seen.add(key)
        queries.append((q, iid))

    for b in (port or {}).get("bonds") or []:
        if float(b.get("qty") or 0) <= 0 and b.get("source") != "favorites" and not b.get("in_favorites"):
            continue
        add(b.get("name") or b.get("ticker") or "", b.get("uid") or b.get("figi") or "")
    for f in (port or {}).get("favorites") or []:
        kind = str(f.get("instrument_type") or "")
        if "BOND" not in kind.upper() and "bond" not in kind.lower():
            continue
        add(f.get("name") or f.get("ticker") or "", f.get("uid") or f.get("figi") or "")
    return queries


def _load_events(client: SandboxClient, instrument_id: str) -> list[BondEvent]:
    events: list[BondEvent] = []
    for et in ("EVENT_TYPE_CPN", "EVENT_TYPE_CALL", "EVENT_TYPE_MTY"):
        try:
            events.extend(client.get_bond_events(instrument_id, et))
        except Exception:
            continue
    return events


def _resolve_hit(client: SandboxClient, query: str, instrument_id: str):
    hits = client.find_instruments(query)
    if instrument_id:
        for h in hits:
            if h.uid == instrument_id or h.figi == instrument_id:
                return h
    return hits[0] if hits else None


def _quiet_card(name: str, ev: BondEvent, source_url: str) -> Card:
    when = (ev.pay_date or ev.real_pay_date or "")[:16].replace("T", " ")
    code = ev.execution or "без кода"
    line = f"Купон {when}: исполнение {code}. Тревожного события в этой проверке нет."
    card = Card(
        issuer_name=name,
        instrument_name=name,
        level="info",
        event_type="none",
        headline="Нового тревожного события нет",
        what_happened=line,
        quote=line,
        quote_position={"start": 0, "end": len(line)},
        source_url=source_url,
        source_date=(ev.pay_date or "")[:19],
        verified=True,
        source_text=line,
    )
    return card


def _price_label(client: SandboxClient, instrument_id: str) -> str:
    try:
        closes = client.get_candles_close(instrument_id, days=15)
    except Exception:
        return ""
    if not closes:
        return ""
    last = closes[-1]
    if last <= 300:
        return f"{last:.2f}% номинала"
    return f"{last:.2f}"


def _apply_memory_copy(card: Card, outcome: str) -> None:
    title, body = push_copy(card)
    card.push_title = title
    if card.event_type in (None, "none"):
        card.push_body = "Нового события нет. Пуш-сообщение не отправляем."
        return
    if outcome == "nothing_new":
        card.push_body = "Событие уже в журнале. С прошлого прогона ничего не изменилось. Пуш не повторяем."
    elif outcome == "baseline":
        card.push_body = (card.headline or "Событие в журнале") + ". Первый снимок в базе, не «только что пришло»."
    else:
        card.push_body = body


def _card_from_event(name: str, ev: BondEvent, kind: str, instrument_id: str) -> Card:
    source_url = f"tinvest://bond-event/{instrument_id}"
    if kind != "alert":
        return _quiet_card(name, ev, source_url)
    msg = events_to_messages(name, [ev], source_prefix="tinvest://bond-event")[0]
    card = build_card(msg.text, KeywordClient(), msg.source_url, msg.published_at, name, name)
    if not card.verified or card.event_type in (None, "none"):
        card = _quiet_card(name, ev, source_url)
    return card


def watch_once(
    *,
    env: dict[str, str] | None = None,
    store: Store | None = None,
    client: SandboxClient | None = None,
    portfolio: dict[str, Any] | None = None,
    sync: bool = True,
    write_ui: bool = True,
    ui_dir: Path | None = None,
) -> dict[str, Any]:
    env = env or {}
    store = store or open_store()
    port = portfolio
    if port is None and sync:
        try:
            port = sync_portfolio_mcp(env)
        except ApiError:
            port = load_cached_portfolio() or {}
    port = port or {}
    if client is None:
        client = market_client(env)

    run_id = store.start_run()
    parts: list[str] = []
    cards: list[Card] = []
    seen_ids: set[str] = set()
    errors: list[str] = []
    llm = choose_client(env, prefer="auto")
    site = (env.get("PUBLIC_BASE_URL") or "https://t-invest-radar.duckdns.org").rstrip("/")
    notify: list[tuple[str, Card]] = []

    for query, iid in bond_queries(port):
        try:
            hit = _resolve_hit(client, query, iid)
        except Exception as e:
            errors.append(f"{query}: {e}")
            continue
        if hit is None:
            errors.append(f"{query}: инструмент не найден")
            continue
        instrument_id = hit.uid or hit.figi or iid
        if instrument_id in seen_ids:
            continue
        seen_ids.add(instrument_id)
        name = hit.name or query
        events = _load_events(client, instrument_id)
        kind, ev = choose_event(events)
        fp = fingerprint(ev)
        prev = store.get_seen(instrument_id)
        outcome = observe(None if prev is None else prev.get("fingerprint"), fp)
        parts.append(outcome)
        store.upsert_seen(instrument_id, name, fp, kind)
        store.add_check(run_id, instrument_id, name, fp, outcome, kind)
        if ev is None or kind != "alert":
            continue
        if not bond_event_fresh(
            pay_date=ev.pay_date,
            real_pay_date=ev.real_pay_date,
            default_date=ev.default_date,
            unseen=outcome in {"baseline", "new"},
        ):
            continue
        card = _card_from_event(name, ev, kind, instrument_id)
        card.ticker = hit.ticker or card.ticker
        card.instrument_url = bond_order_url(hit.isin, hit.ticker, name)
        card.last_price = _price_label(client, instrument_id)
        card = enrich_pulse_fields(card, client=llm)
        card = narrate(card, llm)
        _apply_memory_copy(card, outcome)
        key = ((card.event_thread or {}).get("thread_key") or "")
        if key and not store.comments(key):
            for row in draft_comments(card, llm):
                store.add_comment(key, row["author"], row["body"])
        if card.last_price:
            hp = dict(card.holder_position or {})
            hp["last_price"] = card.last_price
            card.holder_position = hp
        cards.append(card)
        if kind == "alert" and card.level == "red":
            notify.append((fp, card))
        if kind == "alert" and outcome in {"baseline", "new"}:
            store.add_signal(
                run_id, instrument_id, name, card.level or "",
                card.event_type or "", card.headline or "", outcome, fp,
            )

    from .shares import scan_shares
    share_report = scan_shares(client, port, store, env)
    errors.extend(share_report["errors"])
    cards.extend(share_report["alerts"])

    cards.sort(key=lambda c: (
        0 if c.level == "red" else 1 if c.level == "yellow" else 2,
        c.ticker or "",
    ))
    journal = stamp_journal(cards, port)
    outcome = cycle_outcome(parts)
    new_count = parts.count("new")
    quiet_count = parts.count("nothing_new")
    baseline_count = parts.count("baseline")
    detail = json.dumps({"errors": errors, "n": len(cards)}, ensure_ascii=False)
    store.finish_run(run_id, outcome, new_count, quiet_count, baseline_count, detail)
    run = store.last_run() or {}
    journal.update({
        "last_outcome": outcome,
        "last_run_at": run.get("finished_at"),
        "new_count": new_count,
        "quiet_count": quiet_count,
        "baseline_count": baseline_count,
        "store": store.kind,
        "signals_stored": store.counts()["signals"],
    })
    labels = {
        "new": "есть изменение с прошлого прогона",
        "baseline": "первый снимок записан в базу",
        "nothing_new": "нового нет",
    }
    journal["note"] = (
        f"Последний прогон: {labels.get(outcome, outcome)}. "
        f"Облигаций в позициях: {port.get('bonds_n') if port.get('bonds_n') is not None else '—'}. "
        f"В избранном: {port.get('favorites_bonds_n') if port.get('favorites_bonds_n') is not None else '—'}. "
        f"Оценка счетов: {port.get('portfolio_total_rub') if port.get('portfolio_total_rub') is not None else '—'} ₽. "
        f"Журнал и комментарии — {store.kind}. Пуш-сообщение на телефоне — макет."
    )
    for c in cards:
        c.my_signals = dict(journal)

    telegram = []
    for fp, card in notify:
        if store.notice_sent(fp, "telegram"):
            continue
        name = card.instrument_name or card.issuer_name or "облигация"
        if not card.verified or card.level not in {"red", "yellow"}:
            telegram.append({
                "paper": name,
                "ok": False,
                "skipped": "нет проверенного сигнала",
            })
            continue
        url = card_open_url(site, card.ticker or name)
        text = push_text(name, card.headline or card.what_happened or "событие", card.quote or "")
        result = send_telegram(env, text, button_url=url)
        telegram.append({"paper": card.instrument_name, **result})
        if result.get("ok"):
            store.mark_notice(fp, "telegram")

    host = getattr(client, "base", "")
    meta = {
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "events_api": "REST InstrumentsService/GetBondEvents",
        "events_host": host,
        "events_live": host.rstrip("/") == PROD_REST,
        "portfolio_api": port.get("api"),
        "portfolio_host": port.get("host"),
        "portfolio_mode": port.get("mode"),
        "position_source": port.get("position_source"),
        "portfolio_total_rub": port.get("portfolio_total_rub"),
        "bonds_n": port.get("bonds_n"),
        "favorites_bonds_n": port.get("favorites_bonds_n"),
        "mcp_in_demo_path": port.get("position_source") == "mcp",
        "agent": {
            "outcome": outcome,
            "run_id": run_id,
            "store": store.kind,
        },
        "shares_monitored": share_report["checked"],
        "shares_source": "REST MarketDataService/GetCandles CANDLE_INTERVAL_DAY",
        "shares_threshold_pct": 3,
        "shares_crossed": share_report["crossed"],
        "share_alerts": share_report["notes"],
        "shares_note": "Акции из избранного. Сигнал — два последних дневных закрытия T-Invest, не центр раскрытия.",
        "push": "telegram",
        "thread": f"{store.kind} comments",
        "cards": [
            {
                "ticker": c.ticker,
                "name": c.instrument_name or c.issuer_name,
                "level": c.level,
                "event_type": c.event_type,
                "in_favorites": bool((c.holder_position or {}).get("in_favorites")),
                "in_portfolio": bool((c.holder_position or {}).get("in_portfolio")),
            }
            for c in cards
        ],
    }
    if write_ui:
        ui = ui_dir or (ROOT / "ui")
        ui.mkdir(parents=True, exist_ok=True)
        names = {f.name for f in fields(Card)}
        payload = [{k: getattr(c, k) for k in names} for c in cards]
        previous = ui / "cards.json"
        if previous.is_file() and not payload:
            try:
                old = json.loads(previous.read_text(encoding="utf-8"))
            except json.JSONDecodeError:
                old = []
            payload = [
                row for row in old
                if str(row.get("source_url") or "").startswith("demo://")
            ]
        (ui / "cards.json").write_text(
            json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8"
        )
        (ui / "build_meta.json").write_text(
            json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8"
        )

    return {
        "ok": True,
        "outcome": outcome,
        "n": len(cards),
        "new_count": new_count,
        "quiet_count": quiet_count,
        "baseline_count": baseline_count,
        "errors": errors,
        "events_host": host,
        "bonds_n": port.get("bonds_n"),
        "favorites_bonds_n": port.get("favorites_bonds_n"),
        "cards": [c.instrument_name or c.issuer_name for c in cards],
        "levels": [c.level for c in cards],
        "telegram": telegram + share_report["telegram"],
        "shares_checked": share_report["checked"],
        "shares_crossed": share_report["crossed"],
    }
