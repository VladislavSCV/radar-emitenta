"""Единый источник ретро-факта по дефолтным облигациям Мосбиржи (C1).

Читает ``data/retro_cases.json`` — открытую таблицу, собранную
``scripts/build_retro_cases.py`` из публичного MOEX ISS. Все места, где раньше
были захардкожены «−35% d1 / −60% d5 / 32–265 дней», теперь берут числа ТОЛЬКО
отсюда: карточка, ``enrich``, ``meta.metrics.retro_test``, jury-метрики и
``build_jury_demo``. Вторых цифр нет.

Честность: MOEX ISS не публикует дату дефолта, поэтому «реакция вокруг события»
и «опережение сигнала» здесь не восстанавливаются. Единое число — конечное
обесценение дефолтных бумаг: медиана текущей цены в % от номинала и медианная
просадка от пика.
"""
from __future__ import annotations

import json
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2]
_DEFAULT_PATH = _ROOT / "data" / "retro_cases.json"


def load_retro(path: Path | None = None) -> dict:
    """Прочитать таблицу ретро-факта. Пустой dict, если файла нет."""
    p = Path(path) if path else _DEFAULT_PATH
    if not p.is_file():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def _one(data: dict | None = None) -> dict:
    return (data or {}).get("one_number") or {}


def cases(path: Path | None = None) -> list[dict]:
    return list(load_retro(path).get("cases") or [])


def reaction_text(path: Path | None = None) -> dict:
    """Честный общий ретро-факт для карточки (не прогноз по конкретному эмитенту)."""
    d = load_retro(path)
    one = _one(d)
    med = one.get("median_last_price_pct_of_par")
    dd = one.get("median_max_drawdown_pct")
    n = one.get("n")
    if med is None:
        return {
            "one_number": "",
            "detail": "",
            "note": d.get("caveat") or "Ретро-данных нет.",
            "cases_n": 0,
            "source": "",
            "since": None,
        }
    detail = ""
    if dd is not None and n is not None:
        detail = f"просадка от пика ~{dd:.0f}% (n={n}, MOEX ISS)"
    return {
        "one_number": f"дефолтные облигации сейчас ~{med:.1f}% от номинала",
        "detail": detail,
        "note": d.get("caveat") or "",
        "cases_n": n,
        "source": "MOEX ISS",
        "since": None,
    }


def metrics_retro(path: Path | None = None) -> dict:
    """Блок ``meta.metrics.retro_test`` — те же числа из того же файла."""
    d = load_retro(path)
    one = _one(d)
    if not one:
        return {"n": 0, "note": "Ретро-данных нет."}
    return {
        "n": one.get("n"),
        "metric": one.get("metric"),
        "median_last_price_pct_of_par": one.get("median_last_price_pct_of_par"),
        "median_max_drawdown_pct": one.get("median_max_drawdown_pct"),
        "description": one.get("text"),
        "source": d.get("source"),
        "caveat": d.get("caveat"),
        "universe": d.get("universe"),
    }
