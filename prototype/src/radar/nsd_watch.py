"""НРД GetNews → red/yellow карточка → Telegram. Без ключа не падаем."""
from __future__ import annotations

import re
from dataclasses import asdict
from pathlib import Path
from typing import Any

from .card import Card, build_card
from .freshness import disclosure_fresh, moscow_today, parse_day
from .httpjson import ApiError
from .llm import KeywordClient, choose_client
from .notify import card_open_url, push_text, send_telegram
from .pulse import enrich_pulse_fields
from .sources.nsd import NsdClient, NsdMessage, news_to_messages, nsd_fingerprint

ROOT = Path(__file__).resolve().parents[2]


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", (text or "").casefold()).strip()


def favorite_needles(port: dict | None) -> list[str]:
    """Имена/тикеры/isin из избранного и позиций — для матча с лентой НРД."""
    out: list[str] = []
    seen: set[str] = set()

    def add(raw: str) -> None:
        token = (raw or "").strip()
        if len(token) < 2:
            return
        key = _norm(token)
        if key in seen:
            return
        seen.add(key)
        out.append(token)

    for row in (port or {}).get("favorites") or []:
        add(str(row.get("ticker") or ""))
        add(str(row.get("name") or ""))
        add(str(row.get("isin") or ""))
    for row in (port or {}).get("bonds") or []:
        add(str(row.get("ticker") or ""))
        add(str(row.get("name") or ""))
        add(str(row.get("isin") or ""))
    return out


def message_matches_favorites(message: NsdMessage, needles: list[str]) -> bool:
    if not needles:
        return False
    blob = _norm(
        " ".join(
            [
                message.issuer,
                message.text,
                message.ca_type,
                " ".join(message.ticker_hints),
            ]
        )
    )
    for needle in needles:
        n = _norm(needle)
        if len(n) >= 3 and n in blob:
            return True
        # короткие тикеры — точное слово
        if 2 <= len(n) <= 6 and re.search(rf"(?<![a-z0-9а-я]){re.escape(n)}(?![a-z0-9а-я])", blob):
            return True
    return False


def is_nsd_source_url(url: str) -> bool:
    u = (url or "").lower()
    return u.startswith("nsd://") or "nsd.ru" in u or "nsddata.ru" in u


def message_is_fresh(message: NsdMessage) -> bool:
    day = parse_day(message.published_at)
    if day is None:
        # без даты в тесте — не отсекаем сразу; watch всё равно дедупит fingerprint
        return True
    return disclosure_fresh(message.published_at) or day == moscow_today()


def build_nsd_card(message: NsdMessage, *, client=None) -> Card | None:
    client = client or KeywordClient()
    card = build_card(
        message.text,
        client,
        source_url=message.source_url,
        source_date=message.published_at,
        issuer_name=message.issuer,
        instrument_name=message.issuer,
    )
    card = enrich_pulse_fields(card, client=client)
    if not (card.verified and card.quote and card.level in {"red", "yellow"}):
        return None
    card.holder_position = {
        **(card.holder_position or {}),
        "in_favorites": True,
        "position_source": "nsd+favorites",
    }
    return card


def _telegram_ready(env: dict) -> bool:
    return bool((env.get("TELEGRAM_BOT_TOKEN") or "").strip() and (env.get("TELEGRAM_CHAT_ID") or "").strip())


def notify_nsd(env: dict, store, fingerprint: str, card: Card) -> dict:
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
    text = push_text(name, card.headline or "событие эмитента", card.quote or "")
    result = send_telegram(env, text, button_url=url)
    if result.get("ok"):
        store.mark_notice(fingerprint, "telegram")
    result["paper"] = name
    result["open_url"] = url
    return result


def publish_nsd_cards(cards: list[Card], cards_path: Path) -> None:
    existing: list[dict] = []
    if cards_path.is_file():
        import json

        loaded = json.loads(cards_path.read_text(encoding="utf-8"))
        if isinstance(loaded, list):
            existing = [
                row for row in loaded
                if not is_nsd_source_url(str(row.get("source_url") or ""))
            ]
    payload = [*[asdict(c) for c in cards], *existing]
    cards_path.parent.mkdir(parents=True, exist_ok=True)
    import json

    cards_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def scan_nsd_disclosures(
    env: dict,
    port: dict | None,
    store,
    *,
    limit: int = 20,
    write_ui: bool = False,
    ui_dir: Path | None = None,
) -> dict[str, Any]:
    """Тянет GetNews, если есть ключ. Без ключа — skipped, watch не падает."""
    client = NsdClient(env)
    if not client.configured:
        return {
            "ok": False,
            "skipped": "no_nsd_key",
            "hint": "Впишите NSD_API_KEY или NSD_JWT в .env после тестового доступа nsddata.ru",
            "checked": 0,
            "matched": 0,
            "alerts": [],
            "telegram": [],
            "errors": [],
            "notes": [],
        }
    try:
        items = client.news(limit=limit)
    except ApiError as exc:
        return {
            "ok": False,
            "skipped": "nsd_api_error",
            "error": str(exc)[:200],
            "checked": 0,
            "matched": 0,
            "alerts": [],
            "telegram": [],
            "errors": [str(exc)[:200]],
            "notes": [],
        }

    messages = news_to_messages(items)
    needles = favorite_needles(port)
    allow_unmatched = (env.get("RADAR_NSD_SHOW_UNMATCHED") or "").strip() in {"1", "true", "yes"}
    llm = choose_client(env, prefer="auto")
    alerts: list[Card] = []
    telegram: list[dict] = []
    notes: list[dict] = []
    errors: list[str] = []
    matched = 0

    for message in messages:
        if not message_is_fresh(message):
            notes.append({"issuer": message.issuer, "skip": "stale_date", "day": message.published_at})
            continue
        hit = message_matches_favorites(message, needles)
        if not hit and not allow_unmatched:
            notes.append({"issuer": message.issuer, "skip": "not_in_favorites"})
            continue
        matched += 1
        fp = nsd_fingerprint(message)
        seen_id = f"nsd:{message.nsd_id}"
        previous = store.get_seen(seen_id)
        prev_fp = None if previous is None else previous.get("fingerprint")
        if prev_fp == fp:
            outcome = "nothing_new"
        elif not prev_fp:
            outcome = "baseline"
        else:
            outcome = "new"
        store.upsert_seen(seen_id, message.issuer, fp, "alert")
        try:
            card = build_nsd_card(message, client=llm)
        except Exception as exc:
            errors.append(f"{message.issuer}: {exc}")
            continue
        if card is None:
            notes.append({"issuer": message.issuer, "skip": "no_red_yellow_or_quote", "fp": fp})
            continue
        if not hit and allow_unmatched:
            card.unknown = list(card.unknown or []) + [
                "Сообщение из тестовой ленты НРД; точного совпадения с Избранным не было (RADAR_NSD_SHOW_UNMATCHED=1)."
            ]
        alerts.append(card)
        notes.append({
            "issuer": message.issuer,
            "level": card.level,
            "event_type": card.event_type,
            "outcome": outcome,
            "matched_favorites": hit,
        })
        if outcome == "nothing_new" or store.notice_sent(fp, "telegram"):
            continue
        telegram.append(notify_nsd(env, store, fp, card))

    if write_ui and alerts:
        publish_nsd_cards(alerts, (ui_dir or (ROOT / "ui")) / "cards.json")

    return {
        "ok": True,
        "skipped": None,
        "checked": len(messages),
        "matched": matched,
        "alerts": alerts,
        "telegram": telegram,
        "errors": errors,
        "notes": notes,
        "allow_unmatched": allow_unmatched,
        "needles_n": len(needles),
    }
