"""B7: замер проверки цитат на РЕАЛЬНЫХ документах, а не на синтетике.

Читает готовые ленты реальных карточек (ui/cards_disclosure.json +
ui/cards_real.json), для каждой карточки заново проверяет дословное совпадение
цитаты с сохранённым ``source_text`` через ``verify_quote``. Считает n, число
подтверждённых, quote-rate и список отклонённых цитат. Оффлайн, без сети.
"""
from __future__ import annotations

import json
from pathlib import Path

from .quote import verify_quote

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FEEDS = (
    ROOT / "ui" / "cards_disclosure.json",
    ROOT / "ui" / "cards_real.json",
)


def load_records(paths: list[Path] | None = None) -> tuple[list[dict], list[str]]:
    """Склеивает записи из лент реальных документов. Возвращает (записи, источники)."""
    records: list[dict] = []
    used: list[str] = []
    for p in (paths or list(DEFAULT_FEEDS)):
        p = Path(p)
        if not p.is_file():
            continue
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            continue
        if isinstance(data, list):
            records.extend(data)
            used.append(str(p))
    return records, used


def _tally(bucket: list[dict]) -> dict:
    n = len(bucket)
    verified = sum(1 for b in bucket if b["ok"])
    rate = (verified / n) if n else 0.0
    return {
        "n": n,
        "verified": verified,
        "quote_rate": round(rate, 4),
        "quote_rate_pct": round(rate * 100, 1),
    }


def evaluate_quotes(records: list[dict]) -> dict:
    """quote-rate / precision на реальных карточках — с разбивкой по каналам.

    Верхние поля (``n``/``verified``/``quote_rate``/``precision``) считаются по ВСЕМ
    переданным реальным записям. Дополнительно отдаём ``scopes``: отдельно живой
    канал раскрытий (``disclosure_message``) и отдельно реальные документы/СМИ
    (``real_document``) — чтобы число канала (например n=2) не смешивалось с
    примером из СМИ (МГКЛ/Ведомости).
    """
    items: list[dict] = []
    rejected: list[dict] = []
    for r in records:
        if not isinstance(r, dict):
            continue
        quote = (r.get("quote") or "").strip()
        source = r.get("source_text") or ""
        # карточка «нет события» без реального текста в метрику не входит
        if not source or not quote:
            continue
        res = verify_quote(quote, source)
        ev = (r.get("evidence") or "").strip()
        items.append({"ok": bool(res.ok), "evidence": ev})
        if not res.ok:
            rejected.append({
                "issuer": r.get("issuer_name") or "",
                "instrument": r.get("instrument_name") or "",
                "event_type": r.get("event_type"),
                "source_url": r.get("source_url") or "",
                "evidence": ev,
                "reason": res.reason or "цитата не найдена дословно",
                "quote": quote[:160],
            })
    all_t = _tally(items)
    channel = [it for it in items if it["evidence"] == "disclosure_message"]
    media_doc = [it for it in items if it["evidence"] == "real_document"]
    n = all_t["n"]
    verified = all_t["verified"]
    rate = (verified / n) if n else 0.0
    scopes = {
        "channel_disclosure": {**_tally(channel), "label": "живой канал раскрытий (disclosure.ru)"},
        "real_document": {**_tally(media_doc), "label": "реальные документы/СМИ (вкл. Ведомости)"},
        "all_reals": {**all_t, "label": "все реальные загруженные документы"},
    }
    by_evidence: dict[str, dict] = {}
    for ev in sorted({(it["evidence"] or "unknown") for it in items}):
        by_evidence[ev] = _tally([it for it in items if (it["evidence"] or "unknown") == ev])
    return {
        "n": n,
        "verified": verified,
        "rejected_n": len(rejected),
        "quote_rate": round(rate, 4),
        "quote_rate_pct": round(rate * 100, 1),
        "precision": round(rate, 4),
        "rejected": rejected,
        "by_evidence": by_evidence,
        "scopes": scopes,
        "note": (
            "Верхние n/quote_rate — по ВСЕМ реальным записям; scopes.channel_disclosure — "
            "только живой канал раскрытий (disclosure.ru), scopes.real_document — реальные "
            "документы/СМИ (вкл. Ведомости). Синтетика/демо сюда не входят."
        ),
    }


def run(paths: list[Path] | None = None, out_path: Path | None = None) -> dict:
    records, used = load_records(paths)
    result = evaluate_quotes(records)
    result["sources"] = used
    out = Path(out_path) if out_path else ROOT / "data" / "quotes_eval.json"
    out.parent.mkdir(parents=True, exist_ok=True)
    result["out"] = str(out)
    out.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    return result
