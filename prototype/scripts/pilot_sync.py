#!/usr/bin/env python3
"""Синхронизация мини-пилота: живой API → data/pilot/responses.json (честный счётчик).

Зачем: ответы собирает ``ui/pilot.html`` (POST /api/comments, thread_key=pilot),
но файл ``responses.json`` (он кормит счётчик ``pilot`` на сайте/в презе) раньше
правился вручную и рассинхронизировался с реальной базой. Скрипт сводит их,
ничего не выдумывая.

Модель честности (важно — не суммируем лишнее):
  counted_ids  — id ответов из БД, которые считаются НАСТОЯЩИМИ внешними
                 респондентами. Счётчик = len(counted_ids) + offline_n.
  excluded_ids — id ответов, признанных тестами/дублями/неполными (не считаем).
  offline_n    — подтверждённые ответы, собранные ВНЕ живой страницы (руками),
                 которых нет в БД.
  db_total     — сколько всего строк в БД (справочно, не для счётчика).

Ничего не классифицирует автоматически по «умолчанию»: новые (не размеченные)
id показываются отдельно. Пишем в файл только по ``--write``.

Примеры:
  python scripts/pilot_sync.py                      # только показать (dry-run)
  python scripts/pilot_sync.py --count 13,14,15 --exclude 11,12 --write
  python scripts/pilot_sync.py --offline 3 --count-new --write
"""
from __future__ import annotations

import argparse
import json
import statistics
import sys
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "data" / "pilot" / "responses.json"
DEFAULT_URL = "https://t-invest-radar.duckdns.org/api/comments?thread=pilot"

SCALES = ("trust_verified", "trust_bot", "next_step", "recommend")


def fetch(url: str) -> list[dict]:
    """Живые ответы: список {id, author, name, ts, <шкалы>, seconds, seconds_base}."""
    with urllib.request.urlopen(url, timeout=25) as r:  # noqa: S310
        data = json.loads(r.read().decode("utf-8"))
    rows = data.get("comments", []) if isinstance(data, dict) else data
    out: list[dict] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        body = row.get("body")
        try:
            ans = json.loads(body) if isinstance(body, str) else (body or {})
        except (json.JSONDecodeError, TypeError):
            ans = {}
        if not isinstance(ans, dict):
            ans = {}
        item = {"id": row.get("id"), "author": row.get("author"),
                "ts": ans.get("ts") or row.get("created_at"), **{k: ans.get(k) for k in SCALES},
                "seconds": ans.get("seconds"), "seconds_base": ans.get("seconds_base")}
        out.append(item)
    return out


def _num(v):
    return v if isinstance(v, (int, float)) else None


def _mean(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    return round(sum(vals) / len(vals), 2) if vals else None


def summarize(rows: list[dict]) -> dict:
    pairs = [(r["seconds"], r["seconds_base"]) for r in rows
             if _num(r.get("seconds")) is not None and _num(r.get("seconds_base")) is not None
             and r["seconds_base"] > 0]
    reds = [round((b - s) / b * 100, 1) for s, b in pairs]
    return {
        "responses_n": len(rows),
        "trust_verified_mean": _mean([r.get("trust_verified") for r in rows]),
        "trust_bot_mean": _mean([r.get("trust_bot") for r in rows]),
        "next_step_mean": _mean([r.get("next_step") for r in rows]),
        "recommend_mean": _mean([r.get("recommend") for r in rows]),
        "time_pairs": len(pairs),
        "time_reduction_mean_pct": round(sum(reds) / len(reds), 1) if reds else None,
        "time_reduction_median_pct": round(statistics.median(reds), 1) if reds else None,
    }


def load_state() -> dict:
    try:
        d = json.loads(OUT.read_text(encoding="utf-8"))
        return d if isinstance(d, dict) else {}
    except (OSError, ValueError):
        return {}


def _ids(s: str | None) -> list[int]:
    if not s:
        return []
    return [int(x) for x in s.replace(" ", "").split(",") if x.strip()]


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="pilot_sync.py")
    ap.add_argument("--url", default=DEFAULT_URL)
    ap.add_argument("--write", action="store_true", help="записать responses.json")
    ap.add_argument("--count", default=None, help="id ответов считать настоящими (через запятую)")
    ap.add_argument("--exclude", default=None, help="id ответов исключить (тесты/дубли)")
    ap.add_argument("--count-new", action="store_true", help="все неразмеченные id → counted")
    ap.add_argument("--offline", type=int, default=None, help="ответов вне БД (руками)")
    a = ap.parse_args(argv)

    rows = fetch(a.url)
    by_id = {r["id"]: r for r in rows if r.get("id") is not None}
    state = load_state()
    counted = set(int(x) for x in state.get("counted_ids", []) if isinstance(x, int))
    excluded = set(int(x) for x in state.get("excluded_ids", []) if isinstance(x, int))
    offline = int(state.get("offline_n") or 0)

    counted |= set(_ids(a.count))
    excluded |= set(_ids(a.exclude))
    excluded -= counted
    if a.offline is not None:
        offline = a.offline

    unclassified = [i for i in by_id if i not in counted and i not in excluded]
    if a.count_new:
        counted |= set(unclassified)
        unclassified = []

    print(f"БД ответов: {len(rows)}  |  counted: {len(counted)}  offline_n: {offline}  "
          f"excluded: {sorted(excluded)}  неразмечено: {sorted(unclassified)}\n")
    print(f"{'id':>4}  {'имя':12}  {'ts':20}  {'tv':>3} {'tb':>3} {'ns':>3} {'rec':>3}  "
          f"{'сек/база':>12}  статус")
    for r in rows:
        i = r["id"]
        status = "counted" if i in counted else ("excluded" if i in excluded else "?—разметить")
        sec = f'{r.get("seconds")}/{r.get("seconds_base")}'
        print(f"{str(i):>4}  {str(r.get('author'))[:12]:12}  {str(r.get('ts'))[:20]:20}  "
              f"{str(r.get('trust_verified')):>3} {str(r.get('trust_bot')):>3} "
              f"{str(r.get('next_step')):>3} {str(r.get('recommend')):>3}  {sec:>12}  {status}")

    counted_rows = [by_id[i] for i in sorted(counted) if i in by_id]
    summ = summarize(counted_rows)
    total = len(counted) + offline
    print("\nСводка по подтверждённым (counted + offline):")
    print(f"  responses_n = {total}  (counted {len(counted)} + offline {offline})")
    for k in ("trust_verified_mean", "trust_bot_mean", "next_step_mean",
              "recommend_mean", "time_pairs", "time_reduction_mean_pct",
              "time_reduction_median_pct"):
        print(f"  {k}: {summ.get(k)}")

    if unclassified:
        print(f"\nВНИМАНИЕ: {len(unclassified)} ответ(ов) не размечены (id {sorted(unclassified)}). "
              f"Укажите --count/--exclude или --count-new. Счётчик не меняю.")
    if not a.write:
        print("\n[dry-run] файл не изменён. Добавьте --write.")
        return 0
    if unclassified:
        print("\n[--write] отказ: есть неразмеченные ответы. Сначала разметьте все id.")
        return 2

    out = {
        "responses_n": total,
        "need_n": int(state.get("need_n") or 8),
        "label": state.get("label") or "пилот",
        "note": state.get("note") or "Качественный сигнал; для статистики нужно ≥8 ответов.",
        "offline_n": offline,
        "counted_ids": sorted(counted),
        "excluded_ids": sorted(excluded),
        "db_total": len(rows),
        "synced_at": datetime.now(timezone.utc).isoformat(),
        "summary": summ,
    }
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"\n[--write] записано {OUT}  → responses_n = {total} (need {out['need_n']})")
    if total < out["need_n"]:
        print(f"До цели ≥{out['need_n']} не хватает {out['need_n'] - total} ответ(ов).")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
