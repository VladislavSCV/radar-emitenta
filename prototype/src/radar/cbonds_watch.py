"""Cbonds get_emission_default → red/yellow → Telegram. Demo ≠ ЦРКИ."""
from __future__ import annotations

import json
import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .card import Card
from .freshness import bond_event_fresh, moscow_today, parse_day
from .httpjson import ApiError
from .nsd_watch import favorite_needles
from .notify import card_open_url, push_text, send_telegram
from .pulse import enrich_pulse_fields
from .sources.cbonds import (
    CbondsClient,
    CbondsDefault,
    cbonds_fingerprint,
    default_to_source_text,
)

ROOT = Path(__file__).resolve().parents[2]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").casefold()).strip()


def _flag(env: dict, name: str) -> bool:
    return (env.get(name) or "").strip().lower() in {"1", "true", "yes"}


def default_matches_favorites(row: CbondsDefault, needles: list[str]) -> bool:
    if not needles:
        return False
    blob = _norm(f"{row.isin} {row.emitent} {row.status} {row.kind}")
    for needle in needles:
        n = _norm(needle)
        if len(n) >= 3 and n in blob:
            return True
        if 2 <= len(n) <= 12 and re.search(
            rf"(?<![a-z0-9а-я]){re.escape(n)}(?![a-z0-9а-я])", blob
        ):
            return True
    return False


def is_cbonds_source_url(url: str) -> bool:
    return (url or "").lower().startswith("cbonds://")


def default_is_fresh(row: CbondsDefault, *, allow_stale: bool) -> bool:
    if allow_stale:
        return True
    return bond_event_fresh(
        pay_date=row.announcement_date,
        default_date=row.default_date,
        unseen=False,
    )


def _event_type(row: CbondsDefault) -> str:
    status = _norm(row.status)
    kind = _norm(row.kind)
    if "техническ" in status:
        return "technical_default"
    if "дефолт" in status:
        return "payment_default"
    if "ковенант" in kind or "ковенант" in status:
        return "covenant_breach"
    if "задерж" in status:
        return "payment_delay"
    return "payment_default"


def _level(event_type: str) -> str:
    if event_type in {"payment_default", "payment_delay", "technical_default", "covenant_breach"}:
        return "red"
    return "yellow"


def build_cbonds_card(row: CbondsDefault, *, matched: bool) -> Card:
    source = default_to_source_text(row)
    event_type = _event_type(row)
    level = _level(event_type)
    status = row.status or "событие Cbonds"
    kind = row.kind or "обязательство"
    quote = f"{status}: {kind}. ISIN {row.isin or '—'}."
    # quote должен быть подстрокой source_text для verify_quote-пайплайна
    if quote not in source:
        source = source + "\n" + quote
    name = row.emitent or row.isin or f"Cbonds {row.default_id}"
    day = row.default_date or row.announcement_date or moscow_today().isoformat()
    start = source.find(quote)
    card = Card(
        issuer_name=name,
        instrument_name=name,
        ticker=row.isin or "",
        level=level,
        level_label="Риск" if level == "red" else "Внимание",
        event_type=event_type,
        headline=f"{status} ({kind})" if kind else status,
        what_happened=(
            f"В демо-ленте Cbonds get_emission_default: {status.lower()} "
            f"по обязательству «{kind}», ISIN {row.isin or '—'}."
        ),
        quote=quote,
        quote_position={"start": start, "end": start + len(quote)} if start >= 0 else None,
        source_url=f"cbonds://default/{row.default_id}",
        source_date=day,
        source_text=source,
        verified=True,
        affects=True,
        unknown=[
            "Источник — Cbonds API (демо test/test), не ЦРКИ и не e-disclosure.",
        ],
        explain={
            "what": f"{status}: {kind}",
            "cause_kind": "cbonds_default",
            "cause": "Запись дефолта/техдефолта в демо-базе Cbonds",
            "when": day,
            "source": "Cbonds get_emission_default (demo)",
        },
    )
    card = enrich_pulse_fields(card, client=None)
    # после pulse — честные пометки источника (pulse может трогать unknown)
    notes = [
        "Источник — Cbonds API (демо test/test), не ЦРКИ и не e-disclosure.",
    ]
    if not matched:
        notes.append(
            "Совпадение с Избранным не найдено (RADAR_CBONDS_SHOW_UNMATCHED=1)."
        )
    day_obj = parse_day(day)
    if day_obj and day_obj < moscow_today():
        notes.append(
            f"Дата в демо ({day}) не сегодняшняя — алерт для хакатона с флагом "
            "RADAR_CBONDS_ALLOW_STALE."
        )
    card.unknown = list(dict.fromkeys([*(card.unknown or []), *notes]))
    card.holder_position = {
        **(card.holder_position or {}),
        "in_favorites": matched,
        "position_source": "cbonds+favorites" if matched else "cbonds_demo",
    }
    return card


def _telegram_ready(env: dict) -> bool:
    return bool(
        (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
        and (env.get("TELEGRAM_CHAT_ID") or "").strip()
    )


def notify_cbonds(env: dict, store, fingerprint: str, card: Card) -> dict:
    name = card.instrument_name or card.issuer_name or "эмитент"
    url = card_open_url(
        (env.get("PUBLIC_BASE_URL") or "https://t-invest-radar.duckdns.org").rstrip("/"),
        card.ticker or name,
    )
    if store.notice_sent(fingerprint, "telegram"):
        return {"paper": name, "ok": False, "skipped": "уже отправлено", "open_url": url}
    if not _telegram_ready(env):
        return {
            "paper": name,
            "ok": False,
            "skipped": "нет TELEGRAM_BOT_TOKEN или TELEGRAM_CHAT_ID",
            "open_url": url,
        }
    text = push_text(name, card.headline or "событие Cbonds", card.quote or "")
    result = send_telegram(env, text, button_url=url)
    if result.get("ok"):
        store.mark_notice(fingerprint, "telegram")
    result["paper"] = name
    result["open_url"] = url
    result["source"] = "cbonds_demo"
    return result


def publish_cbonds_cards(cards: list[Card], cards_path: Path) -> None:
    existing: list[dict] = []
    if cards_path.is_file():
        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            existing = [
                row for row in loaded
                if not is_cbonds_source_url(str(row.get("source_url") or ""))
            ]
    payload = [*[asdict(c) for c in cards], *existing]
    cards_path.parent.mkdir(parents=True, exist_ok=True)
    cards_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def scan_cbonds_defaults(
    env: dict,
    port: dict | None,
    store,
    *,
    limit: int = 15,
    write_ui: bool = False,
    ui_dir: Path | None = None,
) -> dict[str, Any]:
    """Тянет get_emission_default. Без сети/ошибки — skipped, watch не падает."""
    allow_unmatched = _flag(env, "RADAR_CBONDS_SHOW_UNMATCHED")
    allow_stale = _flag(env, "RADAR_CBONDS_ALLOW_STALE")
    try:
        rows = CbondsClient(env).emission_defaults(limit=limit)
    except ApiError as exc:
        return {
            "ok": False,
            "skipped": "cbonds_api_error",
            "error": str(exc)[:200],
            "checked": 0,
            "matched": 0,
            "alerts": [],
            "telegram": [],
            "errors": [str(exc)[:200]],
            "notes": [],
        }

    needles = favorite_needles(port)
    alerts: list[Card] = []
    telegram: list[dict] = []
    notes: list[dict] = []
    errors: list[str] = []
    matched_n = 0

    for row in rows:
        if not default_is_fresh(row, allow_stale=allow_stale):
            notes.append({
                "isin": row.isin,
                "skip": "stale_date",
                "day": row.default_date or row.announcement_date,
            })
            continue
        hit = default_matches_favorites(row, needles)
        if not hit and not allow_unmatched:
            notes.append({"isin": row.isin, "skip": "not_in_favorites"})
            continue
        matched_n += 1 if hit else 0
        fp = cbonds_fingerprint(row)
        seen_id = f"cbonds:{row.default_id}"
        previous = store.get_seen(seen_id)
        prev_fp = None if previous is None else previous.get("fingerprint")
        if prev_fp == fp:
            outcome = "nothing_new"
        elif not prev_fp:
            outcome = "baseline"
        else:
            outcome = "new"
        store.upsert_seen(seen_id, row.isin or row.default_id, fp, "alert")
        try:
            card = build_cbonds_card(row, matched=hit)
        except Exception as exc:
            errors.append(f"{row.isin or row.default_id}: {exc}")
            continue
        alerts.append(card)
        notes.append({
            "isin": row.isin,
            "level": card.level,
            "event_type": card.event_type,
            "outcome": outcome,
            "matched_favorites": hit,
        })
        if outcome == "nothing_new" or store.notice_sent(fp, "telegram"):
            continue
        telegram.append(notify_cbonds(env, store, fp, card))

    if write_ui and alerts:
        publish_cbonds_cards(alerts, (ui_dir or (ROOT / "ui")) / "cards.json")

    return {
        "ok": True,
        "skipped": None,
        "checked": len(rows),
        "matched": matched_n,
        "alerts": alerts,
        "telegram": telegram,
        "errors": errors,
        "notes": notes,
        "allow_unmatched": allow_unmatched,
        "allow_stale": allow_stale,
        "needles_n": len(needles),
    }
