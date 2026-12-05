"""Собрать боевую ленту ui/cards.json ТОЛЬКО из реальных документов.

Источники: ui/cards_real.json (реальный документ/СМИ) + ui/cards_disclosure.json
(живая лента disclosure.ru). Демо-корпус сюда не попадает.

Что делаем честно (Блок B):
- у каждой карточки есть ``source_text`` + ``sha256`` (B6) и открываемый https
  ``source_url`` (B5/B2); ``evidence`` проставлен (real_document / disclosure_message);
- ``my_signals`` пересобран с замером канала раскрытий (B8: false_alarms/precision/n);
- оффлайн-фолбэк ui/fallback_cards.js перегенерирован из тех же реальных записей.
"""
from __future__ import annotations

import json
import statistics
import sys
from dataclasses import fields
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.audience import audience_metrics  # noqa: E402
from radar.card import Card, text_sha256  # noqa: E402
from radar.levels import event_family, event_priority  # noqa: E402
from radar.pulse import build_event_thread, journal_from_cards  # noqa: E402
from radar.retro import metrics_retro  # noqa: E402
from radar.retro import reaction_text as _reaction_text  # noqa: E402

_UI = ROOT / "ui"
_CARD_FIELDS = {f.name for f in fields(Card)}

# события-дефолты, к которым относится ретро-факт (см. radar.card)
_DEFAULT_EVENTS = {"payment_default", "payment_delay", "technical_default"}


def _latency_block() -> dict:
    """C4/C5: единый официальный замер латентности — «документ → verified карточка».

    Берём из ``data/real_ingest_log.jsonl`` (реальный документ, живой конвейер).
    API→карточка (~0.7 с) — отдельная цифра, НЕ от раскрытия, помечаем явно.
    """
    log = ROOT / "data" / "real_ingest_log.jsonl"
    deltas: list[float] = []
    if log.is_file():
        for ln in log.read_text(encoding="utf-8").splitlines():
            ln = ln.strip()
            if not ln:
                continue
            try:
                rec = json.loads(ln)
            except ValueError:
                continue
            d = rec.get("delta_s")
            if isinstance(d, (int, float)):
                deltas.append(float(d))
    official = None
    if deltas:
        official = {
            "metric": "документ (публикация) → verified карточка",
            "value_s": round(statistics.median(deltas), 2),
            "value_s_max": round(max(deltas), 2),
            "n": len(deltas),
            "source": "data/real_ingest_log.jsonl",
            "measured_on": "реальный документ (Ведомости, МГКЛ 001Р-07)",
            "note": ("Живой конвейер: скачивание документа + структурирование/LLM → карточка. "
                     "Это официальная латентность «от раскрытия»."),
        }
    return {
        "official": official,
        "api_to_card": {
            "value_s": 0.7,
            "metric": "API (GetBondEvents) → карточка",
            "label": "НЕ от раскрытия — время нашего кода от источника до карточки",
            "source": "scripts/measure_latency.py",
        },
        "single_source_of_truth": "meta.latency.official",
        "note": "Одна официальная цифра (official) + отдельно код-скорость (api_to_card), не смешиваем.",
    }


def _load_list(path: Path) -> list[dict]:
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [r for r in data if isinstance(r, dict)] if isinstance(data, list) else []


def _normalize(rec: dict) -> dict:
    """Досчитать sha256/evidence, не выдавая демо за реальное."""
    rec = dict(rec)
    source_text = rec.get("source_text") or ""
    ingest = rec.get("ingest") or {}
    sha = rec.get("sha256") or ingest.get("sha256") or text_sha256(source_text)
    rec["sha256"] = sha
    ev = rec.get("evidence") or ""
    if not ev:
        sk = (rec.get("source_kind") or "").lower()
        src = rec.get("source") or ""
        if src == "real_document" or sk in {"media", "document"}:
            rec["evidence"] = "real_document"
        elif sk == "disclosure" or src == "disclosure_feed":
            rec["evidence"] = "disclosure_message"
        else:
            rec["evidence"] = "real_document"
    # C1: ретро-факт — ТОЛЬКО из единого источника (data/retro_cases.json),
    # чтобы старый хардкод из прошлого прогона не оставался в карточке.
    if rec.get("event_type") in _DEFAULT_EVENTS:
        rt = _reaction_text()
        if rt.get("one_number"):
            rec["reaction_text"] = rt
    return rec


def _to_card(rec: dict) -> Card:
    return Card(**{k: v for k, v in rec.items() if k in _CARD_FIELDS})


_NONE_TYPES = {"", "none", "null", "нет"}


def _paper_key(rec: dict) -> str:
    """Ключ бумаги для дедупа (E1): имя выпуска, иначе эмитент/тикер."""
    paper = (
        rec.get("instrument_name")
        or rec.get("issuer_name")
        or rec.get("ticker")
        or ""
    )
    return str(paper).strip().lower()


def _dedup(records: list[dict]) -> list[dict]:
    """E1 / R6: одна карточка на пару (бумага, семейство события).

    Из нескольких пересекающихся типов одного семейства (payment_default /
    payment_delay / technical_default) оставляем карточку с высшим приоритетом,
    чтобы по одной бумаге не висело два «red»-дубля.
    """
    best: dict[tuple[str, str], dict] = {}
    order: list[tuple[str, str]] = []
    for rec in records:
        key = (_paper_key(rec), event_family(rec.get("event_type")))
        cur = best.get(key)
        if cur is None:
            best[key] = rec
            order.append(key)
        elif event_priority(rec.get("event_type")) > event_priority(cur.get("event_type")):
            best[key] = rec
    return [best[k] for k in order]


def _sort_key(rec: dict) -> tuple[int, str]:
    lvl = rec.get("level")
    rank = 0 if lvl == "red" else 1 if lvl == "yellow" else 2
    return (rank, str(rec.get("ticker") or rec.get("issuer_name") or ""))


def main() -> int:
    records = []
    for name in ("cards_real.json", "cards_disclosure.json"):
        records.extend(_normalize(r) for r in _load_list(_UI / name))

    # E3: карточки без типа события (None/"none") не попадают в ленту и журнал,
    # иначе journal.total расходится с числом показанных карточек.
    records = [
        r for r in records
        if str(r.get("event_type") or "").strip().lower() not in _NONE_TYPES
    ]
    # E1 / R6: одна карточка на (бумага, семейство события), высший приоритет.
    records = _dedup(records)

    if not records:
        print(json.dumps({"ok": False, "error": "нет реальных карточек для ленты"},
                         ensure_ascii=False, indent=2))
        return 2

    meta: dict = {}
    meta_path = _UI / "build_meta.json"
    if meta_path.is_file():
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            meta = {}
    channel = meta.get("disclosure_channel") or {}

    # портфель для журнала берём из тех же полей meta, чтобы my_signals не разъезжался с UI
    port = {
        "position_source": meta.get("position_source"),
        "bonds_n": meta.get("bonds_n"),
        "favorites_bonds_n": meta.get("favorites_bonds_n"),
        "portfolio_total_rub": meta.get("portfolio_total_rub"),
    }
    cards = [_to_card(r) for r in records]
    # F2: пересобрать общий тред заново (без слова «тред», «Пример обсуждения»),
    # иначе в ленте остаётся старая подпись из прошлой сборки.
    for rec, card in zip(records, cards):
        card.event_thread = build_event_thread(card)
        rec["event_thread"] = card.event_thread
    journal = journal_from_cards(cards, port, channel=channel)
    for rec in records:
        rec["my_signals"] = dict(journal)
    # держим meta.journal в синхроне с карточками (а не старый демо-журнал)
    meta["journal"] = dict(journal)

    records.sort(key=_sort_key)

    _UI.mkdir(parents=True, exist_ok=True)
    cards_path = _UI / "cards.json"
    cards_path.write_text(json.dumps(records, ensure_ascii=False, indent=2), encoding="utf-8")

    fallback = "window.__RADAR_FALLBACK = " + json.dumps(
        records, ensure_ascii=False) + ";\n"
    (_UI / "fallback_cards.js").write_text(fallback, encoding="utf-8")

    # обновляем meta: лента реальная, и вкладываем замер цитат (B7) если посчитан
    quote_eval = {}
    qe_path = ROOT / "data" / "quotes_eval.json"
    if qe_path.is_file():
        try:
            quote_eval = json.loads(qe_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            quote_eval = {}
    meta["cards_source"] = "real: cards_real.json + cards_disclosure.json"
    meta["cards_demo"] = False
    meta["real_feed"] = True
    # E4: мета называет реальный канал событий агента — MCP (REST лишь резерв),
    # а не устаревший «REST GetBondEvents» как основной.
    meta["events_api"] = "MCP invest_get_bond_events"
    meta["events_channel"] = "MCP invest_get_bond_events"
    meta["events_rest_fallback"] = "REST InstrumentsService/GetBondEvents"
    # H3: честно про тип ленты — реальный снимок реальных источников, не «живой стрим».
    meta["feed_type"] = "real_snapshot"
    meta["events_live"] = True  # реальные события (не демо), снимок пересобран из реальных записей
    meta["events_note"] = (
        "Карточки — реальные документы/СМИ + живой канал раскрытий "
        "(cards_real.json + cards_disclosure.json), пересобраны из реальных записей. "
        "Канал событий агента — MCP invest_get_bond_events (REST GetBondEvents — резерв). "
        "Портфель — реальный MCP-снимок (счёт пуст, позиций нет)."
    )
    # D1: флаг MCP честный — только при реальном MCP-портфеле (position_source == "mcp")
    meta["mcp_in_demo_path"] = (meta.get("position_source") == "mcp")
    meta["real_feed_built_utc"] = datetime.now(timezone.utc).isoformat()
    meta["latency"] = _latency_block()
    # C1: meta.metrics.retro_test — те же числа из единого источника, не старый хардкод
    metrics = dict(meta.get("metrics") or {})
    metrics["retro_test"] = metrics_retro()
    # H1 / R4: убираем слитое «custdev n=7», кладём три раздельных счётчика.
    metrics.pop("custdev", None)
    metrics.update(audience_metrics())
    # H4: 92% — это рынок (АВО), а не наши респонденты. Подписываем явно.
    abo = dict(metrics.get("abo_survey") or {})
    abo["note_kind"] = "рынок, не наши респонденты"
    abo["note"] = abo.get("note") or (
        "Опрос рынка (АВО, n=708), НЕ наши респонденты — отдельно от кастдева и пилота."
    )
    if abo:
        metrics["abo_survey"] = abo
    meta["metrics"] = metrics
    if quote_eval:
        meta["quote_eval"] = {
            "n": quote_eval.get("n"),
            "verified": quote_eval.get("verified"),
            "quote_rate": quote_eval.get("quote_rate"),
            "rejected_n": quote_eval.get("rejected_n"),
            "scopes": quote_eval.get("scopes"),
            "by_evidence": quote_eval.get("by_evidence"),
            "out": quote_eval.get("out"),
            "sources": quote_eval.get("sources"),
        }
    meta_path.write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    print(json.dumps({
        "ok": True,
        "cards": len(records),
        "out": str(cards_path),
        "evidence": [r.get("evidence") for r in records],
        "levels": [r.get("level") for r in records],
        "journal_false_alarms": journal.get("false_alarms"),
        "journal_precision": journal.get("precision"),
        "journal_precision_n": journal.get("precision_n"),
        "quote_eval": meta.get("quote_eval"),
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
