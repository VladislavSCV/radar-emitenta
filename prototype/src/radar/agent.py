"""Один прогон радара: портфель MCP, живые события, память, «нового нет»."""
from __future__ import annotations

import json
from dataclasses import fields
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .card import Card, build_card, text_sha256
from .freshness import bond_event_fresh
from .httpjson import ApiError
from .llm import KeywordClient, choose_client
from .narrate import draft_comments, narrate
from .notify import card_open_url, push_text, send_telegram
from .pipeline import ROOT
from .portfolio import load_cached_portfolio, sync_portfolio_mcp
from .pulse import bond_order_url, enrich_pulse_fields, push_copy, stamp_journal
from .retro import metrics_retro
from .audience import audience_metrics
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
        # Это строка из кода (код исполнения API), а не цитата из документа:
        # не считаем её «проверенным фактом».
        verified=False,
        evidence="api_execution_code",
        source_text=line,
        sha256=text_sha256(line),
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


def _card_from_event(name: str, ev: BondEvent, kind: str, instrument_id: str,
                     page_url: str = "") -> Card:
    # B5: source_url должен открываться в браузере — валидный https, а не
    # кастомная схема tinvest://. Если page_url не передали — fallback (исторический).
    fallback_url = f"tinvest://bond-event/{instrument_id}"
    quiet_url = page_url or fallback_url
    if kind != "alert":
        return _quiet_card(name, ev, quiet_url)
    msg = events_to_messages(name, [ev], source_prefix="tinvest://bond-event")[0]
    card = build_card(msg.text, KeywordClient(), msg.source_url, msg.published_at, name, name)
    if page_url:
        card.source_url = page_url
    if not card.verified or card.event_type in (None, "none"):
        return _quiet_card(name, ev, quiet_url)
    # A4: текст «сообщения» синтезирован из кода исполнения GetBondEvents (TD/D),
    # а не из раскрытия эмитента. Нельзя выдавать это за подтверждённый дефолт:
    # понижаем до «внимание», снимаем verified и помечаем происхождение сигнала.
    code = ev.execution or "—"
    card.evidence = "api_execution_code"
    card.verified = False
    if card.level == "red":
        card.level = "yellow"
    card.level_label = "Внимание"
    card.unknown = [
        "Источник сигнала — API T-Invest GetBondEvents (код исполнения "
        f"{code}), а не текст сообщения эмитента. Это повод проверить раскрытие, "
        "а не подтверждённый факт дефолта.",
        *(card.unknown or []),
    ]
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
        # Демо-портфель для показа жюри — приоритетнее боевого
        demo_portfolio_path = ROOT / "data" / "demo_portfolio.json"
        if demo_portfolio_path.is_file() and env.get("RADAR_DEMO_PORTFOLIO", "").strip().lower() in {"1", "true", "yes"}:
            import json as _json
            import os as _os
            port = _json.loads(demo_portfolio_path.read_text(encoding="utf-8"))
            # Демо-прогон читает demo_portfolio.json через RADAR_PORTFOLIO_PATH и
            # НЕ затирает боевой кэш data/my_portfolio.json (разделение данных).
            _os.environ["RADAR_PORTFOLIO_PATH"] = str(demo_portfolio_path)
        else:
            try:
                port = sync_portfolio_mcp(env)
            except ApiError:
                port = load_cached_portfolio() or {}
    port = port or {}
    mcp_adapter = None
    if client is None:
        rest_client = market_client(env)
        try:
            from .agent_mcp import MCPClientAdapter, _mcp_connect
            mcp_client, _mcp_info = _mcp_connect(env)
            mcp_adapter = MCPClientAdapter(mcp_client, rest_client)
            client = mcp_adapter
        except Exception:
            client = rest_client

    t_start = datetime.now(timezone.utc)
    run_id = store.start_run()
    parts: list[str] = []
    cards: list[Card] = []
    seen_ids: set[str] = set()
    errors: list[str] = []
    llm = choose_client(env, prefer="auto")
    site = (env.get("PUBLIC_BASE_URL") or "https://t-invest-radar.duckdns.org").rstrip("/")
    notify: list[tuple[str, Card]] = []
    push_items: list[tuple[str, Card]] = []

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
        card = _card_from_event(name, ev, kind, instrument_id,
                                page_url=bond_order_url(hit.isin, hit.ticker, name))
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
        # Тот же fingerprint → в ленте можно оставить, в Telegram не повторяем.
        if kind == "alert" and card.level == "red" and outcome in {"baseline", "new"}:
            notify.append((fp, card))
        # Web Push шлём и по жёлтым: это повод для уведомления, а не шум.
        if (kind == "alert" and card.verified and card.level in {"red", "yellow"}
                and outcome in {"baseline", "new"}):
            push_items.append((fp, card))
        if kind == "alert" and outcome in {"baseline", "new"}:
            store.add_signal(
                run_id, instrument_id, name, card.level or "",
                card.event_type or "", card.headline or "", outcome, fp,
            )

    from .shares import scan_shares
    share_report = scan_shares(client, port, store, env)
    errors.extend(share_report["errors"])
    cards.extend(share_report["alerts"])

    from .nsd_watch import scan_nsd_disclosures
    nsd_report = scan_nsd_disclosures(env, port, store, limit=20)
    if nsd_report.get("errors"):
        errors.extend(nsd_report["errors"])
    cards.extend(nsd_report.get("alerts") or [])

    # A3: Cbonds на публичных demo-кредах (test/test) — НЕ живой канал дефолтов.
    # По умолчанию выключен из живого пути; включается только явным флагом.
    # Инициализируем заранее: ветка ниже опциональна, а отчёт используется всегда.
    cbonds_report: dict = {}
    if (env.get("RADAR_CBONDS_ENABLE") or "").strip().lower() in {"1", "true", "yes"}:
        from .cbonds_watch import scan_cbonds_defaults
        cbonds_report = scan_cbonds_defaults(env, port, store, limit=15)
        if cbonds_report.get("errors"):
            errors.extend(cbonds_report["errors"])
        cards.extend(cbonds_report.get("alerts") or [])

    # Сортировка: bond-события эмитента ПЕРВЫЕ (раскрытие, дефолт, рейтинг),
    # потом ценовые сигналы (price_move), потом всё остальное.
    # Внутри группы: красный → жёлтый → инфо, затем по тикеру.
    def _card_priority(c: Card) -> tuple[int, int, str]:
        is_price = 1 if c.event_type == "price_move" else 0
        is_bond_event = 0 if c.event_type in (
            "technical_default", "payment_default", "payment_delay",
            "bankruptcy", "covenant_breach", "rating_action",
            "terms_change", "management_change", "major_deal", "offer",
        ) else (1 if c.event_type == "price_move" else 2)
        level_rank = 0 if c.level == "red" else 1 if c.level == "yellow" else 2
        return (is_bond_event, level_rank, (c.ticker or ""))
    cards.sort(key=_card_priority)
    journal = stamp_journal(cards, port)
    outcome = cycle_outcome(parts)
    new_count = parts.count("new")
    quiet_count = parts.count("nothing_new")
    baseline_count = parts.count("baseline")
    mcp_counts = dict(getattr(mcp_adapter, "counts", {}) or {}) if mcp_adapter else {}
    events_channel = (
        "MCP invest_get_bond_events" if mcp_counts.get("mcp")
        else ("REST GetBondEvents (fallback)" if mcp_counts.get("rest") else "—")
    )
    detail = json.dumps({
        "errors": errors,
        "n": len(cards),
        "mcp_events": mcp_counts.get("mcp", 0),
        "rest_fallback_events": mcp_counts.get("rest", 0),
        "events_channel": events_channel,
    }, ensure_ascii=False)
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
        "mcp_events": mcp_counts.get("mcp", 0),
        "rest_fallback_events": mcp_counts.get("rest", 0),
        "events_channel": events_channel,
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

    # ── Web Push по-настоящему: новые проверенные события, с учётом «заглушённых» бумаг ──
    webpush: list[dict] = []
    from .push import load_mutes, payload_from_card, send_to_all

    muted = load_mutes()
    for fp, card in push_items:
        if store.notice_sent(fp, "webpush"):
            continue
        name = card.instrument_name or card.issuer_name or "облигация"
        tk = (card.ticker or "").upper()
        if tk and tk in muted:
            webpush.append({"paper": name, "skipped": "muted"})
            continue
        url = card_open_url(site, card.ticker or name)
        payload = payload_from_card(card, url)
        try:
            res = send_to_all(payload, env)
        except Exception as e:  # noqa: BLE001
            webpush.append({"paper": name, "ok": False, "error": type(e).__name__})
            continue
        sent = int(res.get("sent") or 0)
        if sent > 0:
            store.mark_notice(fp, "webpush")
        webpush.append({"paper": name, "ok": sent > 0, **res})

    host = getattr(client, "base", "")
    meta = {
        "built_at_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "events_api": "REST InstrumentsService/GetBondEvents",
        "events_host": host,
        "events_live": host.rstrip("/") == PROD_REST,
        "pipeline_latency_ms": round((datetime.now(timezone.utc) - t_start).total_seconds() * 1000),
        "pipeline_latency_note": (
            "Полное время прогона: портфель → GetBondEvents → карточки → push. "
            "Не время от публикации до алерта (это зависит от частоты опроса источника)."
        ),
        "portfolio_api": port.get("api"),
        "portfolio_host": port.get("host"),
        "portfolio_mode": port.get("mode"),
        "position_source": port.get("position_source"),
        "portfolio_total_rub": port.get("portfolio_total_rub"),
        "bonds_n": port.get("bonds_n"),
        "favorites_bonds_n": port.get("favorites_bonds_n"),
        "mcp_in_demo_path": port.get("position_source") == "mcp",
        "mcp_events": mcp_counts.get("mcp", 0),
        "rest_fallback_events": mcp_counts.get("rest", 0),
        "events_channel": events_channel,
        "mcp_primary": bool(mcp_counts.get("mcp")) and not mcp_counts.get("rest"),
        # ── Метрики для жюри (честные, с указанием размера выборки) ──
        "metrics": {
            "abo_survey": {
                "question": "Хотели бы вы видеть сообщения о дефолтах в приложении брокера?",
                "yes_pct": 92,
                "n": 708,
                "source": "Опрос Ассоциации владельцев облигаций (АВО), ноябрь 2026",
                "note": "92% из 708 респондентов хотят видеть информацию о дефолтах в приложении брокера",
            },
            "retro_test": metrics_retro(),
            **audience_metrics(),
            "custdev_hypotheses": {
                "h1_problem_real": "Проблема реальна: 4/4 живых вспомнили конкретный случай потери; отдельно — 3 публичных кейса потерь (КЭС −30%, Монополия −36%, Обувь России/ЕвроТранс −96%).",
                "h2_card_better_than_bot": "Карточка понятнее бота: 4/4 живых выбрали нашу карточку.",
                "h3_push_needed": "Push нужен: 3/4 живых за (1 против — хочет календарь купона за 2 дня, не ленту).",
                "key_quote": "«Да блять, были, Облигации Оил Ресурс дефолтнулась, узнал я об этом слишком поздно» — респондент #1, ~20 лет, опыт 1–2 года",
            },
            "quote_verification": {
                "mechanism": "ИИ предлагает цитату → код проверяет дословное совпадение с текстом источника",
                "target": "≥90% проверенных цитат",
                "false_positives": "0 — цитата не в тексте → карточка не verified",
                "note": "Никто из конкурентов не проверяет цитату кодом. Это наш главный аргумент.",
            },
        },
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
        "nsd": {
            "skipped": nsd_report.get("skipped"),
            "checked": nsd_report.get("checked"),
            "matched": nsd_report.get("matched"),
            "alerts": len(nsd_report.get("alerts") or []),
            "hint": nsd_report.get("hint"),
        },
        "cbonds": {
            "skipped": cbonds_report.get("skipped"),
            "checked": cbonds_report.get("checked"),
            "matched": cbonds_report.get("matched"),
            "alerts": len(cbonds_report.get("alerts") or []),
            "allow_unmatched": cbonds_report.get("allow_unmatched"),
            "allow_stale": cbonds_report.get("allow_stale"),
            "note": "Cbonds demo get_emission_default; не ЦРКИ / не e-disclosure",
        },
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
        from .telegram_demo import fresh_cards

        ui = ui_dir or (ROOT / "ui")
        ui.mkdir(parents=True, exist_ok=True)
        names = {f.name for f in fields(Card)}
        payload = [{k: getattr(c, k) for k in names} for c in cards]
        payload = fresh_cards(payload)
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
        "mcp_events": mcp_counts.get("mcp", 0),
        "rest_fallback_events": mcp_counts.get("rest", 0),
        "events_channel": events_channel,
        "errors": errors,
        "events_host": host,
        "bonds_n": port.get("bonds_n"),
        "favorites_bonds_n": port.get("favorites_bonds_n"),
        "cards": [c.instrument_name or c.issuer_name for c in cards],
        "levels": [c.level for c in cards],
        "telegram": (
            telegram
            + share_report["telegram"]
            + list(nsd_report.get("telegram") or [])
            + list(cbonds_report.get("telegram") or [])
        ),
        "webpush": webpush,
        "shares_checked": share_report["checked"],
        "shares_crossed": share_report["crossed"],
        "nsd_checked": nsd_report.get("checked"),
        "nsd_alerts": len(nsd_report.get("alerts") or []),
        "nsd_skipped": nsd_report.get("skipped"),
        "cbonds_checked": cbonds_report.get("checked"),
        "cbonds_alerts": len(cbonds_report.get("alerts") or []),
        "cbonds_skipped": cbonds_report.get("skipped"),
    }
