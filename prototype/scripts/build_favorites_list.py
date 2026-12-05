"""Build ui/favorites_list.json — зеркало избранного Т-Инвестиций.

Источник — снимок MCP invest_get_favorite_instruments (data/my_portfolio.json).
Экран «Избранное» в приложении показывает ровно этот список (порядок как в
ответе MCP), тап по строке ведёт в карточку инструмента в Т-Инвестициях.
Ничего не выдумываем: только name / ticker / type / ссылка.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "data" / "my_portfolio.json"
PULSE = ROOT / "ui" / "favorites_pulse.json"
OUT = ROOT / "ui" / "favorites_list.json"

TYPE_LABEL = {
    "INSTRUMENT_TYPE_SHARE": "Акция",
    "INSTRUMENT_TYPE_BOND": "Облигация",
    "INSTRUMENT_TYPE_ETF": "Фонд",
    "INSTRUMENT_TYPE_CURRENCY": "Валюта",
}
TYPE_PATH = {
    "INSTRUMENT_TYPE_SHARE": "stocks",
    "INSTRUMENT_TYPE_BOND": "bonds",
    "INSTRUMENT_TYPE_ETF": "etfs",
    "INSTRUMENT_TYPE_CURRENCY": "currencies",
}


def url_for(f: dict) -> str:
    seg = TYPE_PATH.get(f.get("instrument_type") or "")
    if not seg:
        return "https://www.tbank.ru/invest/"
    ident = (f.get("isin") or f.get("ticker") or "").strip()
    if not ident:
        return "https://www.tbank.ru/invest/"
    return f"https://www.tbank.ru/invest/{seg}/{ident}/"


def main() -> int:
    data = json.loads(SRC.read_text(encoding="utf-8"))
    favs = data.get("favorites") or []

    # Карточка облигации в Т-Инвестициях открывается по ISIN, а в списке
    # избранного ISIN часто пуст и есть только тикер/SECID. Подтягиваем ISIN
    # из favorites_pulse.json (там по 3 облигациям есть корректный ISIN).
    isin_by_ticker: dict[str, str] = {}
    if PULSE.exists():
        try:
            pulse = json.loads(PULSE.read_text(encoding="utf-8"))
            for b in pulse.get("bonds") or []:
                tk = (b.get("ticker") or "").strip()
                isin = (b.get("isin") or "").strip()
                if tk and isin:
                    isin_by_ticker[tk] = isin
        except Exception:
            pass

    items = []
    for f in favs:
        t = f.get("instrument_type") or ""
        ticker = f.get("ticker") or ""
        isin = f.get("isin") or ""
        if t == "INSTRUMENT_TYPE_BOND" and not isin:
            isin = isin_by_ticker.get(ticker, "")
        enriched = {"instrument_type": t, "ticker": ticker, "isin": isin}
        items.append(
            {
                "name": f.get("name") or ticker,
                "ticker": ticker,
                "type": t,
                "type_label": TYPE_LABEL.get(t, ""),
                "isin": isin,
                "class_code": f.get("class_code") or "",
                "url": url_for(enriched),
            }
        )
    payload = {
        "source": "MCP invest_get_favorite_instruments",
        "synced": bool(data.get("synced")),
        "total": len(items),
        "bonds_n": sum(1 for x in items if x["type"] == "INSTRUMENT_TYPE_BOND"),
        "items": items,
    }
    OUT.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {OUT} total={payload['total']} bonds={payload['bonds_n']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
