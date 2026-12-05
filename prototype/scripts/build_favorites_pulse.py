#!/usr/bin/env python3
"""Прототип: строит ui/favorites_pulse.json — движение избранных облигаций в %.

Данные реальные: публичный MOEX ISS, дневные свечи. Проценты считаются по close.
Без советов и прогнозов — только факт движения.
"""
from __future__ import annotations

import json
import ssl
import urllib.parse
import urllib.request
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PORTFOLIO = ROOT / "data" / "my_portfolio.json"
OUT = ROOT / "ui" / "favorites_pulse.json"

CTX = ssl.create_default_context()
CTX.check_hostname = False
CTX.verify_mode = ssl.CERT_NONE

BASE = "https://iss.moex.com/iss/engines/stock/markets/bonds/securities/{secid}/candles.json"


def http_json(url: str) -> dict:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20, context=CTX) as r:
        return json.loads(r.read())


def candles(secid: str) -> list[tuple[str, float]]:
    """[(begin_date, close), ...] по возрастанию даты."""
    frm = (date.today() - timedelta(days=150)).isoformat()
    q = urllib.parse.urlencode({"iss.meta": "off", "interval": 24, "from": frm})
    j = http_json(BASE.format(secid=urllib.parse.quote(secid)) + "?" + q)
    cols = j["candles"]["columns"]
    rows = j["candles"]["data"]
    ci = {c: i for i, c in enumerate(cols)}
    out = []
    for r in rows:
        close = r[ci.get("close")]
        begin = r[ci.get("begin")]
        if close is None or not begin:
            continue
        out.append((str(begin)[:10], float(close)))
    return out


def pct_change(series: list[tuple[str, float]], back: int) -> float | None:
    if len(series) < 2:
        return None
    last = series[-1][1]
    idx = max(0, len(series) - 1 - back)
    base = series[idx][1]
    if not base:
        return None
    return round((last - base) / base * 100, 2)


def spark(series: list[tuple[str, float]], n: int = 30) -> list[float]:
    vals = [v for _, v in series[-n:]]
    return [round(v, 4) for v in vals]


def main() -> None:
    port = json.loads(PORTFOLIO.read_text(encoding="utf-8"))
    bonds = [b for b in (port.get("bonds") or []) if (b.get("source") == "favorites" or b.get("in_favorites"))]
    result = []
    for b in bonds:
        secid = b.get("ticker") or b.get("isin") or ""
        if not secid:
            continue
        name = b.get("name") or secid
        try:
            series = candles(secid)
        except Exception as e:  # noqa: BLE001
            print(f"[skip] {secid} candles: {e}")
            continue
        if len(series) < 2:
            print(f"[skip] {secid}: few candles ({len(series)})")
            continue
        last_date, last_close = series[-1]
        result.append({
            "ticker": b.get("ticker") or secid,
            "name": name,
            "isin": b.get("isin") or "",
            "last_pct_of_face": round(last_close, 3),
            "last_date": last_date,
            "change_1d": pct_change(series, 1),
            "change_1w": pct_change(series, 5),
            "change_1m": pct_change(series, 21),
            "spark": spark(series, 30),
            "spark_from": series[-min(30, len(series))][0],
            "spark_to": last_date,
            "points": len(series),
        })
        print(f"[ok] {secid} {name}: last={last_close} 1d={result[-1]['change_1d']} 1w={result[-1]['change_1w']} 1m={result[-1]['change_1m']}")

    payload = {
        "as_of": date.today().isoformat(),
        "generated_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "MOEX ISS, дневные свечи (close), % от номинала",
        "note": "Только факт движения цены. Не прогноз и не рекомендация.",
        "bonds": result,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"written {OUT} ({len(result)} bonds)")


if __name__ == "__main__":
    main()
