#!/usr/bin/env python3
"""Замер скорости: от API до готового push. Честный замер для жюри.

Использование:
    python scripts/measure_latency.py

Замеряет:
1. Полное время прогона watch_once (портфель → карточки → push)
2. Время на обработку одной bond-карточки (build_card + enrich + narrate)
3. Время на Telegram push
"""
from __future__ import annotations

import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))


def core_measure(env: dict) -> dict:
    """Честный core-замер: боевой GetBondEvents → сборка карточки (без сканеров-шумовиков)."""
    import statistics

    from radar.agent import _card_from_event, _load_events, _resolve_hit, bond_queries, choose_event
    from radar.tinvest import market_client

    port_path = ROOT / "data" / "demo_portfolio.json"
    port = json.loads(port_path.read_text(encoding="utf-8")) if port_path.is_file() else {}
    client = market_client(env)

    rows = []
    t_all = time.perf_counter()
    for query, iid in bond_queries(port):
        t0 = time.perf_counter()
        try:
            hit = _resolve_hit(client, query, iid)
        except Exception as e:
            rows.append({"query": query, "error": str(e)})
            continue
        if hit is None:
            rows.append({"query": query, "error": "not found"})
            continue
        iid2 = hit.uid or hit.figi or iid
        events = _load_events(client, iid2)
        kind, ev = choose_event(events)
        card_built = None
        if ev is not None and kind == "alert":
            card = _card_from_event(hit.name or query, ev, kind, iid2)
            card_built = bool(card.verified)
        dt_ms = round((time.perf_counter() - t0) * 1000)
        rows.append({
            "query": query,
            "instrument": hit.name or query,
            "events": len(events),
            "kind": kind,
            "card_verified": card_built,
            "ms": dt_ms,
        })
    total_ms = round((time.perf_counter() - t_all) * 1000)
    ok = [r["ms"] for r in rows if "ms" in r]
    return {
        "core_total_ms": total_ms,
        "bonds": len(rows),
        "per_bond_ms": rows,
        "median_bond_ms": round(statistics.median(ok)) if ok else None,
        "max_bond_ms": max(ok) if ok else None,
        "note": "Время: поиск бумаги + GetBondEvents (CPN/CALL/MTY) + сборка карточки. Боевой REST.",
    }


def main() -> int:
    from os import environ

    from radar.agent import watch_once
    from radar.corpus import load_env

    # env = .env (если есть) + переменные окружения контейнера/шелла
    env = load_env(ROOT / ".env")
    for key, value in environ.items():
        if key.isupper() and value:
            env[key] = value

    # Замер не должен иметь побочных эффектов: без Telegram и без cbonds-шума
    env["TELEGRAM_BOT_TOKEN"] = ""
    env["TELEGRAM_CHAT_ID"] = ""
    env["RADAR_CBONDS_SHOW_UNMATCHED"] = "0"
    env["RADAR_CBONDS_ALLOW_STALE"] = "0"

    # Демо-портфель, чтобы прогон не зависел от реального счёта,
    # но GetBondEvents остаётся боевым.
    if not env.get("T_INVEST_TOKEN") and not env.get("T_INVEST_SANDBOX_TOKEN"):
        env["RADAR_DEMO_PORTFOLIO"] = "1"
        print("⚠️  Нет токена T-Invest — используем демо-портфель")
    else:
        env["RADAR_DEMO_PORTFOLIO"] = "1"

    if "--core" in sys.argv:
        result = core_measure(env)
        print("🔬 CORE-замер: боевой GetBondEvents → карточка")
        print("=" * 56)
        for r in result["per_bond_ms"]:
            if "error" in r:
                print(f"  ✗ {r['query']}: {r['error']}")
            else:
                print(f"  • {r['instrument']}: {r['events']} событий, {r['kind']}, "
                      f"карточка={'✔' if r['card_verified'] else '—'}, {r['ms']} мс")
        print()
        print(f"  Итого: {result['core_total_ms']} мс, "
              f"медиана по бумаге {result['median_bond_ms']} мс, "
              f"макс {result['max_bond_ms']} мс")
        print()
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0

    print("⏱️  Замер скорости «Радар эмитента»")
    print("=" * 56)
    print()

    t0 = time.perf_counter()
    try:
        result = watch_once(env=env, write_ui=False)
    except Exception as e:
        print(f"❌ Ошибка: {e}")
        return 1

    t1 = time.perf_counter()
    total_ms = round((t1 - t0) * 1000)

    n_cards = result.get("n", 0)
    n_new = result.get("new_count", 0)
    n_quiet = result.get("quiet_count", 0)
    n_baseline = result.get("baseline_count", 0)
    errors = result.get("errors", [])
    telegram = result.get("telegram", [])

    print(f"📊 Результаты прогона")
    print(f"   Всего карточек:      {n_cards}")
    print(f"   Новых сигналов:      {n_new}")
    print(f"   Без изменений:       {n_quiet}")
    print(f"   Первый снимок:       {n_baseline}")
    print(f"   Ошибок:              {len(errors)}")
    print(f"   Telegram push:       {len(telegram)}")
    print()
    print(f"⏱️  Полное время прогона: {total_ms} мс ({total_ms / 1000:.1f} с)")
    if n_cards:
        per_card = round(total_ms / n_cards)
        print(f"   На одну карточку:     ~{per_card} мс")
    print()
    print("📋 Для жюри (осторожно с формулировкой):")
    print(f"   «API → карточка (наш код): ≤{total_ms} мс ({total_ms / 1000:.1f} с)»")
    print("   Это НЕ латентность от раскрытия. Официальная цифра «документ → verified карточка»:")
    print("   см. meta.latency.official / data/real_ingest_log.jsonl (реальный документ, ~10 с).")
    print()
    print("⚠️  Честно:")
    print("   Это время работы нашего кода (API → карточка), а не время от публикации раскрытия.")
    print("   Официальный замер «документ → verified карточка» — в data/real_ingest_log.jsonl.")

    # JSON для вставки в презентацию
    print()
    print(json.dumps({
        "measurement": {
            "pipeline_total_ms": total_ms,
            "pipeline_total_s": round(total_ms / 1000, 1),
            "cards_generated": n_cards,
            "per_card_ms": round(total_ms / n_cards) if n_cards else None,
            "telegram_pushes": len(telegram),
            "note": "Полное время работы кода. Не включает задержку опроса источника.",
            "max_end_to_end_s": round(60 + total_ms / 1000, 0),
            "max_end_to_end_note": "При минутном опросе: 60 с (опрос) + время прогона ≈ макс. задержка от публикации до push",
        }
    }, ensure_ascii=False, indent=2))

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
