"""Портфельные алерты: раскрытие эмитента → его облигации → пересечение с профилем.

Идея: у профиля (реальный счёт через MCP или тестовый watchlist) есть бумаги.
Когда по эмитенту одной из этих бумаг выходит сообщение в живой ленте раскрытий
(`disclosure.ru`, см. `disclosure_feed`), мы собираем verified-карточку, находим
её облигации на MOEX ISS и оставляем только те, что реально в профиле. Итог —
`ui/alerts.json`: список алертов «по вашим бумагам» + заготовка ДЕМО на случай,
когда по профилю сегодня совпадений нет (чтобы демонстрация уведомления работала
всегда, но была честно помечена).

Правила честности:
- алерт показывается ТОЛЬКО по бумаге из профиля (пересечение по ISIN);
- заготовка (`demo_fallback`) всегда `demo=true` и явно помечена;
- источник/цитата — из живого раскрытия, а не из синтетики.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .disclosure_feed import (
    build_message_card,
    feed_record,
    moex_bonds_for_issuer,
    poll_feed,
    _http_get,
)

ROOT = Path(__file__).resolve().parents[2]
PORTFOLIO_PATH = ROOT / "data" / "my_portfolio.json"
TEST_PROFILE_PATH = ROOT / "data" / "watch_profile.json"
ALERTS_PATH = ROOT / "ui" / "alerts.json"

_PRIORITY = {"red": 3, "yellow": 2, "info": 1}


def _read_json(path: Path) -> dict[str, Any] | None:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def _norm_isin(isin: Any) -> str:
    return str(isin or "").strip().upper()


def _profile_from_payload(payload: dict[str, Any] | None, kind: str) -> dict[str, Any]:
    """Свести payload портфеля (bonds + favorites) в индекс по ISIN."""
    payload = payload or {}
    isins: dict[str, dict[str, Any]] = {}
    for b in payload.get("bonds") or []:
        isin = _norm_isin(b.get("isin"))
        if not isin:
            continue
        qty = float(b.get("qty") or 0)
        isins[isin] = {
            "ticker": b.get("ticker") or "",
            "name": b.get("name") or "",
            "qty": qty,
            "value_rub": float(b.get("value_rub") or 0),
            "in_portfolio": qty > 0,
            "in_favorites": bool(b.get("in_favorites")),
            "source": b.get("source") or "portfolio",
        }
    # избранное без позиции тоже наблюдается
    for f in payload.get("favorites") or []:
        isin = _norm_isin(f.get("isin"))
        if not isin:
            continue
        if isin in isins:
            isins[isin]["in_favorites"] = True
            continue
        isins[isin] = {
            "ticker": f.get("ticker") or "",
            "name": f.get("name") or "",
            "qty": 0,
            "value_rub": 0,
            "in_portfolio": False,
            "in_favorites": True,
            "source": "favorites",
        }
    bonds_n = sum(1 for v in isins.values() if v["in_portfolio"])
    fav_n = sum(1 for v in isins.values() if v["in_favorites"])
    return {
        "kind": kind,
        "isins": isins,
        "bonds_n": bonds_n,
        "favorites_n": fav_n,
        "total_rub": float(payload.get("portfolio_total_rub") or 0),
        "synced": bool(payload.get("synced")) or bool(isins),
    }


def load_profile(
    source: str = "auto",
    portfolio_path: Path | None = None,
    test_path: Path | None = None,
) -> dict[str, Any]:
    """Профиль наблюдения.

    source: auto|real|test.
    - real: data/my_portfolio.json (реальный счёт через MCP, приоритет);
    - test: data/watch_profile.json (тестовый набор бумаг);
    - auto: real, если в нём есть бумаги; иначе test.
    Возвращает {kind, isins: {ISIN: {...}}, bonds_n, favorites_n, total_rub, synced}.
    """
    portfolio_path = portfolio_path or PORTFOLIO_PATH
    test_path = test_path or TEST_PROFILE_PATH
    real = _profile_from_payload(_read_json(portfolio_path), "real")
    test = _profile_from_payload(_read_json(test_path), "test")

    if source == "real":
        return real
    if source == "test":
        return test
    # auto
    if real["isins"]:
        return real
    return test


def match_bonds(card_bonds: list[dict] | None, profile: dict[str, Any]) -> list[dict]:
    """Оставить облигации раскрытия, которые есть в профиле (пересечение по ISIN)."""
    isins = (profile or {}).get("isins") or {}
    out: list[dict] = []
    for b in card_bonds or []:
        isin = _norm_isin(b.get("isin"))
        if not isin or isin not in isins:
            continue
        pos = isins[isin]
        out.append({
            "isin": isin,
            "secid": b.get("secid"),
            "shortname": b.get("shortname"),
            "emitent_inn": b.get("emitent_inn"),
            "in_portfolio": pos.get("in_portfolio", False),
            "in_favorites": pos.get("in_favorites", False),
            "qty": pos.get("qty", 0),
            "value_rub": pos.get("value_rub", 0),
            "ticker": pos.get("ticker", ""),
            "name": pos.get("name", ""),
        })
    return out


def _notification(record: dict, matched: list[dict]) -> dict[str, str]:
    issuer = record.get("issuer_name") or "Эмитент"
    head = record.get("headline") or record.get("event_type") or "Раскрытие"
    if matched:
        paper = (matched[0].get("shortname") or matched[0].get("name")
                 or matched[0].get("ticker") or issuer)
    else:
        paper = issuer
    n = len(matched)
    where = "в портфеле" if any(m.get("in_portfolio") for m in matched) else "в избранном"
    title = f"Радар · {paper}"
    body = f"{head}. По вашей бумаге {where}: {n}."
    return {"title": title, "body": body}


def _card_view(record: dict) -> dict[str, Any]:
    """Разбор для показа в приложении: поля verified-карточки, собранной из текста.

    Фронт рисует по этому объекту карточку алерта (что случилось / цитата /
    что проверить / ссылка на оригинал). Ничего не досочиняем — только то,
    что уже есть в карточке раскрытия.
    """
    disc = record.get("disclosure") or {}
    return {
        "what_happened": record.get("what_happened") or record.get("headline") or "",
        "quote": record.get("quote") or "",
        "level_label": record.get("level_label") or "",
        "deadline": record.get("deadline"),
        "impact": record.get("impact") or None,
        "source_date": record.get("source_date") or disc.get("date"),
        "source_url": disc.get("url") or record.get("source_url") or "",
        "evidence": record.get("evidence") or "disclosure_message",
        "verified": bool(record.get("verified")),
    }


def build_alert(record: dict, matched: list[dict], profile: dict[str, Any]) -> dict[str, Any]:
    level = record.get("level") or "info"
    return {
        "id": (record.get("disclosure") or {}).get("message_id"),
        "issuer": record.get("issuer_name"),
        "event_type": record.get("event_type"),
        "level": level,
        "headline": record.get("headline"),
        "quote": record.get("quote"),
        "source_url": (record.get("disclosure") or {}).get("url"),
        "date": (record.get("disclosure") or {}).get("date"),
        "verified": bool(record.get("verified")),
        "priority": _PRIORITY.get(level, 0),
        "matched": matched,
        "bonds_matched_n": len(matched),
        "notification": _notification(record, matched),
        "card": _card_view(record),
        "profile_kind": (profile or {}).get("kind"),
        "demo": False,
    }


def demo_fallback(profile: dict[str, Any] | None = None) -> dict[str, Any]:
    """Заготовка для показа уведомления, когда по профилю сегодня нет совпадений.

    Всегда `demo=true`: это пример того, как выглядит алерт, а не факт по профилю.
    """
    return {
        "id": "demo-fallback",
        "issuer": "ООО «Монополия»",
        "event_type": "technical_default",
        "level": "red",
        "headline": "Признаки технического дефолта",
        "quote": "Технический дефолт по выпуску: Монополия 001P-06 (ISIN RU000A108FR8).",
        "source_url": "https://www.disclosure.ru/rus/corpnews/index.shtml",
        "date": None,
        "verified": True,
        "priority": 3,
        "matched": [{
            "isin": "RU000A108FR8",
            "shortname": "Монополия 001P-06",
            "in_portfolio": True,
            "in_favorites": True,
            "qty": 25,
            "value_rub": 15000.0,
            "ticker": "MONO1P6",
            "name": "Монополия 001P-06",
        }],
        "bonds_matched_n": 1,
        "notification": {
            "title": "Радар · MONO1P6",
            "body": "Признаки технического дефолта. По вашей бумаге в портфеле: 1 выпуск.",
        },
        "card": {
            "what_happened": "Технический дефолт по выпуску: Монополия 001P-06 (ISIN RU000A108FR8).",
            "quote": "Технический дефолт по выпуску: Монополия 001P-06 (ISIN RU000A108FR8).",
            "level_label": "Дефолт-риск",
            "deadline": None,
            "impact": {"direction": "negative",
                       "text": "По документу есть проблемы с выплатой или обязательствами. Имеет смысл открыть бумагу и спокойно разобраться."},
            "source_date": None,
            "source_url": "https://www.disclosure.ru/rus/corpnews/index.shtml",
            "evidence": "demo_corpus",
            "verified": True,
        },
        "profile_kind": (profile or {}).get("kind"),
        "demo": True,
    }


def pull_alerts(
    limit: int = 20,
    source: str = "auto",
    client=None,
    out_path: Path | None = None,
    only_relevant: bool = True,
    push: bool = False,
    push_dry: bool = False,
    env: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Опрос живой ленты → алерты только по бумагам профиля → ui/alerts.json.

    Возвращает сводку. Не падает, если лента недоступна (ok=false, error=...).
    """
    from .llm import KeywordClient

    client = client or KeywordClient()
    profile = load_profile(source)
    out_path = out_path or ALERTS_PATH

    summary: dict[str, Any] = {
        "ok": True,
        "profile_kind": profile.get("kind"),
        "profile_bonds_n": profile.get("bonds_n"),
        "profile_favorites_n": profile.get("favorites_n"),
        "scanned": 0,
        "relevant": 0,
        "alerts": 0,
        "out": str(out_path),
    }

    try:
        items = poll_feed(limit=limit, only_relevant=False)
    except Exception as exc:  # noqa: BLE001
        summary.update({"ok": False, "error": f"feed недоступен: {exc}"})
        return summary
    summary["scanned"] = len(items)
    relevant = [it for it in items if it["relevant"]] if only_relevant else items
    summary["relevant"] = len(relevant)

    alerts: list[dict] = []
    errors: list[dict] = []
    for it in relevant:
        try:
            _, _, page = _http_get(it["url"])
            card, timing, _parsed = build_message_card(it, page, client=client)
        except Exception as exc:  # noqa: BLE001
            errors.append({"id": it.get("id"), "error": str(exc)})
            continue
        if not card.verified or not timing.get("quote_ok"):
            errors.append({"id": it.get("id"), "reason": "цитата не подтверждена"})
            continue
        try:
            bonds = moex_bonds_for_issuer(it.get("issuer") or "", inn=timing.get("inn"))
        except Exception:  # noqa: BLE001
            bonds = []
        rec = feed_record(card, it, timing, bonds)
        matched = match_bonds(rec.get("bonds"), profile)
        if not matched:
            continue
        alerts.append(build_alert(rec, matched, profile))

    alerts.sort(key=lambda a: (a["priority"], str(a.get("date") or "")), reverse=True)

    # Пуш — только по НОВЫМ алертам этого прогона (дедуп по message_id, мьюты).
    # Историю из файла не пушим: уведомляем лишь о том, что нашли сейчас.
    push_report = None
    if push:
        from .push import deliver_new_alerts
        try:
            push_report = deliver_new_alerts(alerts, env or {}, dry_run=push_dry)
        except Exception as exc:  # noqa: BLE001
            push_report = [{"error": f"push failed: {exc}"}]

    # Экран «центр раскрытий» — накопление недавних алертов, а не мгновенный
    # срез top-N: тихий час не должен обнулять то, что уже показали. Мержим с
    # тем, что уже лежит в out_path (дедуп по id+date), новое перекрывает старое.
    existing: list[dict] = []
    try:
        prev = json.loads(out_path.read_text(encoding="utf-8")) if out_path.is_file() else {}
        existing = prev.get("alerts") or []
    except (OSError, ValueError):
        existing = []
    merged_by_key: dict[str, dict] = {}
    for a in existing + alerts:
        key = f"{a.get('id') or a.get('issuer') or ''}|{a.get('date') or ''}"
        merged_by_key[key] = a
    merged = list(merged_by_key.values())
    merged.sort(key=lambda a: (a.get("priority", 0), str(a.get("date") or "")), reverse=True)
    merged = merged[:60]

    payload = {
        "generated_utc": __import__("datetime").datetime.now(
            __import__("datetime").timezone.utc).isoformat(),
        "profile": {
            "kind": profile.get("kind"),
            "bonds_n": profile.get("bonds_n"),
            "favorites_n": profile.get("favorites_n"),
        },
        "alerts": merged,
        # заготовка нужна фронту, чтобы всегда было что показать на демо
        "demo_fallback": demo_fallback(profile),
    }
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    summary["alerts"] = len(alerts)
    summary["alerts_total"] = len(merged)
    summary["match_ids"] = [a["id"] for a in alerts]
    summary["errors"] = errors
    summary["demo_fallback_used"] = not alerts
    if push_report is not None:
        summary["push"] = push_report
    return summary
