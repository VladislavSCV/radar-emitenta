"""Бэктест качества: fidelity цитат на РЕАЛЬНЫХ раскрытиях + точность типизации событий.

Это замер, а не демо. Две независимые оси, которые НЕЛЬЗЯ склеивать в одно число:

A) FIDELITY / «ИИ не врёт» (основная ось, реальные живые документы).
   Берём реальные сообщения раскрытий (disclosure.ru / АК&М) и прогоняем через
   настоящий ``build_card`` с **реальным LLM**. Проверяем, что цитата, которую
   вернула модель, — дословная подстрока исходного текста (``verify_quote``).
   Ground truth здесь объективный — сам текст документа. Метрика воспроизводима
   и не требует ручной разметки. Именно это доказывает «ИИ не выдумывает факты».

B) DETECTION / типизация (curated labeled set).
   На размеченном наборе (реальный документ МГКЛ + 3 фикстуры + 15 синтетических
   сообщений с авторскими метками «истинного» типа) считаем confusion matrix и
   per-class precision/recall/F1/accuracy. ВАЖНО: метки авторские/из текста, это
   НЕ field ground truth, n мал. Не выдаём это за полевую выборку.

C) CONTEXT / внешний ground truth по дефолтам.
   MOEX ISS HASDEFAULT / HASTECHNICALDEFAULT — внешняя разметка «сколько реальных
   дефолтов есть во вселенной». Это НЕ recall нашего детектора: у нас нет истории
   раскрытий по всем этим бумагам, поэтому recall на всём поле не считается.

Запуск:  python -m radar.backtest [--limit N] [--no-llm] [--out PATH]
"""
from __future__ import annotations

import json
import statistics
import time
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

from .card import build_card
from .corpus import load_env, load_corpus, parse_corpus
from .llm import KeywordClient, choose_client
from .quote import verify_quote

ROOT = Path(__file__).resolve().parents[2]
FIXTURES = ROOT / "tests" / "fixtures"

# Авторская разметка синтетического корпуса (по содержанию сообщений).
# Это НЕ полевые метки — только функциональная проверка типизации.
SYNTH_GOLD = [
    "payment_default", "payment_default", "payment_default",  # 1-3 неисполнение/невыплата
    "payment_delay", "payment_delay",                          # 4-5 задержка
    "technical_default", "technical_default",                  # 6-7 технический дефолт
    "offer", "rating_action", "management_change",             # 8-10 оферта/рейтинг/кадры
    "terms_change", "major_deal", "bankruptcy",                # 11-13 условия/сделка/банкротство
    "covenant_breach", "none",                                 # 14-15 ковенант/исполнено
]

# Авторская разметка фикстур (по имени файла).
FIXTURE_GOLD = {
    "synthetic_1_default.txt": "payment_default",
    "synthetic_2_offer.txt": "offer",
    "synthetic_3_price.txt": "price_drop",
}


def _client(use_llm: bool):
    if not use_llm:
        return KeywordClient()
    env = load_env(ROOT / ".env")
    return choose_client(env, prefer="auto")


# ---------------------------------------------------------------- A) fidelity ---
def live_quote_fidelity(limit: int, client, delay: float = 0.4) -> dict:
    """Реальные раскрытия → реальный LLM → проверка дословности цитаты.

    Ground truth = текст документа. Считаем долю карточек, где цитата модели
    дословно найдена в тексте, и долю полностью подтверждённых (verified).
    """
    from . import disclosure_feed as df

    items = df.poll_feed(limit=max(limit, 1), only_relevant=False)[:limit]
    rows: list[dict] = []
    error = None
    for it in items:
        t0 = time.perf_counter()
        try:
            _, _, page = df._http_get(it["url"])
            parsed = df.parse_message(page, it)
            text = parsed["text"]
            if not text or len(text) < 20:
                rows.append({"id": it["id"], "skip": "пустой текст"})
                continue
            card = build_card(
                text, client,
                source_url=it["url"], source_date=it.get("date", ""),
                issuer_name=it.get("issuer") or "", instrument_name=it.get("issuer") or "",
            )
            qr = verify_quote(card.quote, text) if card.quote else None
            dt = time.perf_counter() - t0
            # gold по официальному заголовку сообщения (независимый сигнал)
            gold_type, gold_level, gold_relevant = df.classify_event(it.get("event") or it.get("title") or "")
            rows.append({
                "id": it["id"],
                "issuer": it.get("issuer"),
                "event": (it.get("event") or "")[:80],
                "pred_type": card.event_type,
                "pred_level": card.level,
                "verified": bool(card.verified),
                "quote_ok": (qr.ok if qr else False),
                "has_quote": bool(card.quote),
                "gold_type": gold_type,
                "gold_relevant": bool(gold_relevant),
                "latency_s": round(dt, 3),
                "warnings": card.warnings[:3],
            })
        except Exception as exc:  # noqa: BLE001
            rows.append({"id": it["id"], "error": str(exc)})
        time.sleep(delay)

    ok_rows = [r for r in rows if r.get("has_quote") is not None and "error" not in r and "skip" not in r]
    with_quote = [r for r in ok_rows if r["has_quote"]]
    verified = [r for r in with_quote if r["quote_ok"]]
    fully = [r for r in with_quote if r["verified"]]
    lat = [r["latency_s"] for r in ok_rows if "latency_s" in r]

    # бинарная детекция «сигнал vs фон» против официального заголовка
    tp = sum(1 for r in ok_rows if r["pred_level"] in ("red", "yellow") and r["gold_relevant"])
    fp = sum(1 for r in ok_rows if r["pred_level"] in ("red", "yellow") and not r["gold_relevant"])
    fn = sum(1 for r in ok_rows if r["pred_level"] not in ("red", "yellow") and r["gold_relevant"])
    prec = tp / (tp + fp) if (tp + fp) else None
    rec = tp / (tp + fn) if (tp + fn) else None

    return {
        "n_items": len(rows),
        "n_scored": len(ok_rows),
        "n_with_quote": len(with_quote),
        "quote_verified": len(verified),
        "quote_fidelity_pct": round(100 * len(verified) / len(with_quote), 1) if with_quote else None,
        "fully_verified": len(fully),
        "verified_pct": round(100 * len(fully) / len(with_quote), 1) if with_quote else None,
        "latency_median_s": round(statistics.median(lat), 2) if lat else None,
        "latency_max_s": round(max(lat), 2) if lat else None,
        "event_type_dist": dict(Counter(r["pred_type"] or "null" for r in ok_rows)),
        "signal_vs_background": {
            "tp": tp, "fp": fp, "fn": fn,
            "precision": round(prec, 3) if prec is not None else None,
            "recall": round(rec, 3) if rec is not None else None,
            "note": "gold = официальный заголовок сообщения (classify_event), не ручная разметка",
        },
        "rows": rows,
    }


# ---------------------------------------------------------------- B) typing -----
def _load_curated() -> list[dict]:
    """Curated labeled set: реальный документ + фикстуры + синтетика."""
    cases: list[dict] = []

    # реальный документ (МГКЛ) — gold из содержания/теста
    real = ROOT / "data" / "real_documents.txt"
    if real.is_file():
        for m in parse_corpus(real.read_text(encoding="utf-8")):
            gold = "technical_default"  # МГКЛ: технический дефолт по купону
            cases.append({"origin": "real_document", "name": m.issuer or "real",
                          "text": m.text, "gold": gold})

    # фикстуры
    for fn, gold in FIXTURE_GOLD.items():
        p = FIXTURES / fn
        if p.is_file():
            cases.append({"origin": "fixture", "name": fn,
                          "text": p.read_text(encoding="utf-8"), "gold": gold})

    # синтетика (авторская разметка)
    syn = ROOT / "data" / "synthetic_corpus.txt"
    if syn.is_file():
        msgs = parse_corpus(syn.read_text(encoding="utf-8"))
        for i, m in enumerate(msgs):
            if i < len(SYNTH_GOLD):
                cases.append({"origin": "synthetic", "name": m.issuer or f"syn{i}",
                              "text": m.text, "gold": SYNTH_GOLD[i]})
    return cases


def _prf(pred: list[str], gold: list[str]) -> dict:
    labels = sorted(set(gold) | set(pred))
    per: dict[str, dict] = {}
    for lab in labels:
        tp = sum(1 for p, g in zip(pred, gold) if p == lab and g == lab)
        fp = sum(1 for p, g in zip(pred, gold) if p == lab and g != lab)
        fn = sum(1 for p, g in zip(pred, gold) if p != lab and g == lab)
        prec = tp / (tp + fp) if (tp + fp) else 0.0
        rec = tp / (tp + fn) if (tp + fn) else 0.0
        f1 = (2 * prec * rec / (prec + rec)) if (prec + rec) else 0.0
        per[lab] = {"support": sum(1 for g in gold if g == lab),
                    "precision": round(prec, 3), "recall": round(rec, 3), "f1": round(f1, 3)}
    macro_f1 = round(sum(v["f1"] for v in per.values()) / len(per), 3) if per else 0.0
    return {"per_class": per, "macro_f1": macro_f1}


def typing_benchmark(client, delay: float = 0.0) -> dict:
    cases = _load_curated()
    rows: list[dict] = []
    for c in cases:
        try:
            card = build_card(c["text"], client, issuer_name=c["name"])
            pred = card.event_type or "null"
            qr = verify_quote(card.quote, c["text"]) if card.quote else None
            rows.append({"origin": c["origin"], "gold": c["gold"], "pred": pred,
                         "correct": pred == c["gold"],
                         "quote_ok": (qr.ok if qr else False),
                         "has_quote": bool(card.quote)})
        except Exception as exc:  # noqa: BLE001
            rows.append({"origin": c["origin"], "gold": c["gold"], "pred": "ERROR",
                         "correct": False, "error": str(exc)})
        if delay:
            time.sleep(delay)
    gold = [r["gold"] for r in rows]
    pred = [r["pred"] for r in rows]
    acc = round(sum(1 for r in rows if r["correct"]) / len(rows), 3) if rows else 0.0
    with_quote = [r for r in rows if r.get("has_quote")]
    return {
        "n": len(rows),
        "accuracy": acc,
        "correct": sum(1 for r in rows if r["correct"]),
        "quote_ok_in_set": sum(1 for r in with_quote if r["quote_ok"]),
        "quote_with_quote": len(with_quote),
        "by_origin": {o: {"n": sum(1 for r in rows if r["origin"] == o),
                          "correct": sum(1 for r in rows if r["origin"] == o and r["correct"])}
                      for o in sorted({r["origin"] for r in rows})},
        "confusion": _confusion(gold, pred),
        **_prf(pred, gold),
        "rows": rows,
    }


def _confusion(gold: list[str], pred: list[str]) -> dict:
    m: dict[str, dict[str, int]] = {}
    for g, p in zip(gold, pred):
        m.setdefault(g, {})
        m[g][p] = m[g].get(p, 0) + 1
    return m


# ---------------------------------------------------------------- C) context ----
def defaults_context() -> dict:
    p = ROOT / "data" / "moex_defaults_scan.json"
    if not p.is_file():
        return {}
    d = json.loads(p.read_text(encoding="utf-8"))
    defaults = d.get("defaults", [])
    real = [x for x in defaults if x.get("has_default")]
    tech = [x for x in defaults if x.get("has_tech_default") and not x.get("has_default")]
    return {
        "universe_corp_bonds": d.get("universe_corp_bonds"),
        "sampled": d.get("sampled"),
        "fetched": d.get("fetched"),
        "flag_rows": len(defaults),
        "has_default": len(real),
        "tech_default_only": len(tech),
        "note": ("MOEX ISS HASDEFAULT/HASTECHNICALDEFAULT — внешняя разметка. "
                 "Это НЕ recall детектора: истории раскрытий по всей вселенной у нас нет."),
    }


# ---------------------------------------------------------------- run ----------
def run(limit: int = 20, use_llm: bool = True, out: Path | None = None) -> dict:
    client = _client(use_llm)
    started = datetime.now(timezone.utc).isoformat()
    result = {
        "generated_utc": started,
        "client": type(client).__name__,
        "fidelity_real_live": live_quote_fidelity(limit, client),
        "typing_benchmark": typing_benchmark(client),
        "defaults_context": defaults_context(),
        "caveats": [
            "Fidelity: ground truth = verbatim source text; объективно и воспроизводимо.",
            "Typing: curated/synthetic labels, n мал — не полевая выборка.",
            "Defaults: MOEX-флаги это внешний факт наличия дефолтов, НЕ recall системы.",
            "Живой n зависит от текущей ленты disclosure.ru на момент прогона.",
        ],
    }
    outp = out or (ROOT / "data" / "backtest.json")
    outp.parent.mkdir(parents=True, exist_ok=True)
    outp.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    result["out"] = str(outp)
    return result


def _main(argv: list[str] | None = None) -> int:
    import argparse
    ap = argparse.ArgumentParser(prog="radar.backtest")
    ap.add_argument("--limit", type=int, default=20)
    ap.add_argument("--no-llm", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args(argv)
    r = run(limit=a.limit, use_llm=not a.no_llm, out=Path(a.out) if a.out else None)
    fid = r["fidelity_real_live"]
    typ = r["typing_benchmark"]
    print(json.dumps({
        "client": r["client"],
        "fidelity": {k: fid[k] for k in ("n_items", "n_with_quote", "quote_fidelity_pct",
                                          "verified_pct", "latency_median_s", "event_type_dist")},
        "typing": {k: typ[k] for k in ("n", "accuracy", "correct", "macro_f1")},
        "defaults_context": r["defaults_context"],
        "out": r["out"],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(_main())
