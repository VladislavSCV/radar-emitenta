#!/usr/bin/env python3
"""Собрать открытую таблицу ретро-факта по дефолтным облигациям Мосбиржи.

Источник — публичный MOEX ISS (iss.moex.com), без авторизации:
  • флаги HASDEFAULT / HASTECHNICALDEFAULT по бумаге (какие выпуски дефолтные);
  • месячные свечи (interval=31) — история цены в % от номинала.

Что строим и чего НЕ строим (честность):
  • MOEX ISS НЕ отдаёт дату дефолта → «реакция за 1/5 дней вокруг события»
    и «опережение сигнала» из этих данных не восстанавливаются. Это прямо
    записывается в поле ``caveat``.
  • Что восстанавливается точно: текущая цена дефолтной бумаги в % от номинала
    и максимальная просадка от пика к минимуму по её собственной истории.

Запуск:
    python scripts/build_retro_cases.py            # из prototype/, нужна сеть
Пишет:
    data/retro_cases.json   (машинный единый источник)
    docs/retro_cases.md     (открытая таблица для человека/жюри)
"""
from __future__ import annotations

import json
import ssl
import statistics
import time
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCAN = ROOT / "data" / "moex_defaults_scan.json"
OUT_JSON = ROOT / "data" / "retro_cases.json"
OUT_MD = ROOT / "docs" / "retro_cases.md"

_UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
       "(KHTML, like Gecko) Chrome/126.0 Safari/537.36")
_CTX = ssl.create_default_context()
_CTX.check_hostname = False
_CTX.verify_mode = ssl.CERT_NONE


def _get(url: str, tries: int = 4):
    last = None
    for _ in range(tries):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": _UA,
                                                       "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=40, context=_CTX) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.7)
    raise last  # type: ignore[misc]


def _series(secid: str) -> list[tuple[str, float]]:
    """Месячные закрытия: [(YYYY-MM, close_pct), ...] в хронологическом порядке."""
    j = _get(f"https://iss.moex.com/iss/engines/stock/markets/bonds/securities/"
             f"{secid}/candles.json?from=2018-01-01&till=2030-01-01&interval=31&iss.meta=off")
    c = j.get("candles", {})
    cols = c.get("columns", [])
    data = c.get("data", [])
    if not data or "close" not in cols:
        return []
    iC, iB = cols.index("close"), cols.index("begin")
    out = []
    for row in data:
        if row[iC] is None:
            continue
        out.append((str(row[iB])[:7], float(row[iC])))
    out.sort(key=lambda x: x[0])
    return out


def _case(secid: str, name: str, isin: str, flags: dict) -> dict:
    base = {
        "issuer": name,
        "secid": secid,
        "isin": isin or secid,
        "has_default": bool(flags.get("has_default")),
        "has_tech_default": bool(flags.get("has_tech_default")),
        "matdate": flags.get("matdate"),
    }
    try:
        series = _series(secid)
    except Exception as exc:  # noqa: BLE001
        return {**base, "traded": False, "error": f"MOEX candles: {exc}"}
    if not series:
        return {**base, "traded": False,
                "note": "Не торговалась на бирже (нет свечей) — цены нет."}
    vals = [v for _, v in series]
    first = series[0]
    last = series[-1]
    # максимальная просадка от пика к минимуму в хронологическом порядке
    peak = vals[0]
    peak_at = series[0][0]
    mdd = 0.0
    dd_peak_at = series[0][0]
    trough_at = series[0][0]
    for (m, v) in series:
        if v > peak:
            peak, peak_at = v, m
        dd = (v - peak) / peak if peak else 0.0
        if dd < mdd:
            mdd, dd_peak_at, trough_at = dd, peak_at, m
    peak_at = dd_peak_at
    return {
        **base,
        "traded": True,
        "months": len(series),
        "first_month": first[0],
        "first_price_pct": round(first[1], 2),
        "last_month": last[0],
        "last_price_pct": round(last[1], 2),
        "min_price_pct": round(min(vals), 2),
        "max_price_pct": round(max(vals), 2),
        "max_drawdown_pct": round(mdd * 100, 1),
        "peak_at": peak_at,
        "trough_at": trough_at,
        "drop_from_first_pct": round(last[1] - first[1], 1),
    }


def main() -> int:
    scan = json.loads(SCAN.read_text(encoding="utf-8"))
    defaults = [d for d in scan.get("defaults", []) if d.get("has_default")]
    cases = []
    for d in defaults:
        c = _case(d["secid"], d.get("name") or d["secid"], d.get("isin"), d)
        cases.append(c)
        print(json.dumps({k: c.get(k) for k in ("issuer", "last_price_pct",
                                                "max_drawdown_pct", "traded")},
                         ensure_ascii=False))
        time.sleep(0.2)

    priced = [c for c in cases if c.get("traded") and c.get("last_price_pct") is not None]
    lasts = [c["last_price_pct"] for c in priced]
    mdds = [c["max_drawdown_pct"] for c in priced]
    med_last = round(statistics.median(lasts), 2) if lasts else None
    med_mdd = round(statistics.median(mdds), 1) if mdds else None
    never = [c["issuer"] for c in cases if not c.get("traded")]

    text = (
        f"Медиана текущей цены дефолтных облигаций — ~{med_last}% от номинала; "
        f"медианная просадка от пика — ~{med_mdd}% "
        f"(n={len(priced)} из {len(cases)} дефолтных бумаг"
        + (f"; {len(never)} не торговалась" if never else "")
        + ")."
    )

    payload = {
        "generated": "2026-12-03",
        "source": ("MOEX ISS (iss.moex.com) — флаги HASDEFAULT/HASTECHNICALDEFAULT "
                   "+ история цен (месячные свечи). Публичные данные без авторизации."),
        "definition": ("Для бумаг, которые MOEX помечает как дефолтные (HASDEFAULT=1): "
                       "текущая цена в % от номинала и максимальная просадка от пика к "
                       "минимуму по собственной истории бумаги."),
        "caveat": ("MOEX ISS НЕ публикует дату дефолта. Поэтому «реакция за 1/5 дней вокруг "
                   "события» и «опережение сигнала (32–265 дней)» из этих данных НЕ "
                   "восстанавливаются и здесь не приводятся. Это конечное обесценение "
                   "дефолтных бумаг, а не прогноз по конкретному эмитенту."),
        "universe": {
            "defaults_scanned": len(defaults),
            "with_price": len(priced),
            "never_traded": len(never),
        },
        "one_number": {
            "metric": "median_last_price_pct_of_par",
            "median_last_price_pct_of_par": med_last,
            "median_max_drawdown_pct": med_mdd,
            "n": len(priced),
            "text": text,
        },
        "cases": cases,
    }
    OUT_JSON.parent.mkdir(parents=True, exist_ok=True)
    OUT_JSON.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")

    # ── открытая таблица ──
    lines = [
        "# Ретро-факт по дефолтным облигациям Мосбиржи",
        "",
        f"Источник: {payload['source']}",
        "",
        f"**{text}**",
        "",
        "| Эмитент / бумага | ISIN | Флаг MOEX | Цена сейчас, % ном. | Макс. просадка | "
        "Первый месяц | Последний месяц | Торговалась |",
        "|---|---|---|---|---|---|---|---|",
    ]
    for c in cases:
        flag = ("дефолт" + (" + техдефолт" if c.get("has_tech_default") else "")) \
            if c.get("has_default") else ("техдефолт" if c.get("has_tech_default") else "—")
        if c.get("traded"):
            lines.append(
                f"| {c['issuer']} | {c['isin']} | {flag} | {c['last_price_pct']:.2f}% | "
                f"{c['max_drawdown_pct']:.1f}% | {c['first_month']} | {c['last_month']} | да |"
            )
        else:
            lines.append(
                f"| {c['issuer']} | {c['isin']} | {flag} | — | — | — | — | нет |"
            )
    lines += ["", "## Оговорка (честность)", "", payload["caveat"], ""]
    OUT_MD.write_text("\n".join(lines), encoding="utf-8")

    print(json.dumps({"ok": True, "one_number": payload["one_number"],
                      "out": str(OUT_JSON), "md": str(OUT_MD)}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
