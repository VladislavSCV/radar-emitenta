"""Счётчики аудитории: три раздельных, никогда не суммируем (H1 / R4).

- ``custdev_live``   — живые интервью (реальные разговоры);
- ``custdev_public`` — публичные кейсы/источники, **НЕ интервью**;
- ``pilot``          — ответы мини-пилота (качественный сигнал, нужно ≥8).

Каждое значение читается из **своего** файла, а не из одного общего «n»:
    data/custdev/live.json
    data/custdev/public.json
    data/pilot/responses.json

Одно «n = 7» (смесь живых и публичных) использовать запрещено.
"""
from __future__ import annotations

import json
from pathlib import Path

from .pipeline import ROOT

_DATA = ROOT / "data"


def _load_json(path: Path, default: dict) -> dict:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return dict(default)
    return data if isinstance(data, dict) else dict(default)


def counters() -> dict:
    """Три независимых счётчика из трёх независимых файлов."""
    live = _load_json(_DATA / "custdev" / "live.json", {})
    public = _load_json(_DATA / "custdev" / "public.json", {})
    pilot = _load_json(_DATA / "pilot" / "responses.json", {})

    live_n = int(live.get("n") or len(live.get("interviews") or []))
    public_src = int(public.get("sources_n") or 0)
    public_loss = int(public.get("loss_cases_n") or 0)
    pilot_n = int(pilot.get("responses_n") or 0)
    pilot_need = int(pilot.get("need_n") or 8)

    return {
        "custdev_live": {
            "n": live_n,
            "label": "живые интервью",
            "unit": "разговоров",
            "note": live.get("note")
            or "Реальные живые разговоры. Не смешивать с публичными кейсами.",
            "source": "data/custdev/live.json",
        },
        "custdev_public": {
            "n": public_src,
            "loss_cases_n": public_loss,
            "label": "публичные кейсы (НЕ интервью)",
            "unit": "источников",
            "note": public.get("note")
            or "Публичные источники, НЕ интервью. Из них — кейсы потерь.",
            "source": "data/custdev/public.json",
        },
        "pilot": {
            "n": pilot_n,
            "need_n": pilot_need,
            "label": "пилот",
            "unit": "ответов",
            "note": pilot.get("note")
            or "Качественный сигнал; для статистики нужно ≥8 ответов.",
            "source": "data/pilot/responses.json",
        },
    }


def audience_metrics() -> dict:
    """Блок для ``metrics``: три **отдельных** ключа, без общего «n»."""
    c = counters()
    return {
        "custdev_live": c["custdev_live"],
        "custdev_public": c["custdev_public"],
        "pilot": c["pilot"],
        "audience_note": (
            "Три раздельных счётчика, никогда не суммируются: custdev_live "
            "(живые интервью) / custdev_public (публичные кейсы, НЕ интервью) / "
            "pilot (ответы, нужно ≥8)."
        ),
    }
