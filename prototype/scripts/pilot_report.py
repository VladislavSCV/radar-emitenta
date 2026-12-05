#!/usr/bin/env python3
"""Сводка мини-пилота «Радар эмитента».

Читает ответы из демо-базы (thread=pilot) и считает честную метрику для слайда.
Ничего не выдумывает: если ответов мало — так и пишет.

Запуск:
    python run.py serve   # или боевой сервер
    python scripts/pilot_report.py [URL]
По умолчанию URL = https://t-invest-radar.duckdns.org/api/comments?thread=pilot
"""
from __future__ import annotations

import json
import statistics
import sys
import urllib.request

DEFAULT_URL = "https://t-invest-radar.duckdns.org/api/comments?thread=pilot"


def fetch(url: str):
    with urllib.request.urlopen(url, timeout=20) as r:  # noqa: S310
        data = json.loads(r.read().decode("utf-8"))
    rows = data.get("comments", []) if isinstance(data, dict) else data
    out = []
    for row in rows:
        body = row.get("body") if isinstance(row, dict) else row
        try:
            ans = json.loads(body)
        except (json.JSONDecodeError, TypeError):
            continue
        if isinstance(ans, dict):
            out.append(ans)
    return out


def mean(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    return round(sum(vals) / len(vals), 2) if vals else None


def main() -> int:
    url = sys.argv[1] if len(sys.argv) > 1 else DEFAULT_URL
    ans = fetch(url)
    n = len(ans)
    print(f"Ответов в базе: {n}")
    if n == 0:
        print("Пока пусто. Разошлите ссылку /pilot.html и соберите ответы.")
        return 0

    tv = mean([a.get("trust_verified") for a in ans])
    tb = mean([a.get("trust_bot") for a in ans])
    ns = mean([a.get("next_step") for a in ans])
    rec = mean([a.get("recommend") for a in ans])
    tv_list = [a.get("trust_verified") for a in ans if isinstance(a.get("trust_verified"), (int, float))]
    tb_list = [a.get("trust_bot") for a in ans if isinstance(a.get("trust_bot"), (int, float))]

    pairs = [
        (a.get("seconds"), a.get("seconds_base"))
        for a in ans
        if isinstance(a.get("seconds"), (int, float))
        and isinstance(a.get("seconds_base"), (int, float))
        and a.get("seconds_base") > 0
    ]
    red = None
    if pairs:
        reds = [(b - s) / b * 100 for s, b in pairs if b > 0]
        red = round(sum(reds) / len(reds), 0)

    print(f"  доверие «Проверено кодом»: {tv} / 10   (n={len(tv_list)})")
    print(f"  доверие обычному боту:     {tb} / 10   (n={len(tb_list)})")
    print(f"  понятность след. шага:     {ns} / 10")
    print(f"  порекомендуют:             {rec} / 10")
    if pairs:
        print(f"  время понять: приложение {mean([s for s,_ in pairs])} с vs обычный бот {mean([b for _,b in pairs])} с "
              f"→ короче на {red}% (медиана −{round((statistics.median([b for _,b in pairs])-statistics.median([s for s,_ in pairs]))/statistics.median([b for _,b in pairs])*100)}%)")
    else:
        print("  время: пары «наше/обычный бот» не заполнены — процент не считаем.")

    print("\nСлайд-строка (подставить в презу):")
    parts = [f"{n} чел.", f"доверие {tv} vs {tb} из 10"]
    if red is not None:
        parts.append(f"время решения −{red}%")
    print("  «Мини-пилот, " + " · ".join(parts) + ".»")
    print("\nЧестность: кастдев/пилот — сигнал, не статзначимость. Если n<8 — так и говорим.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
