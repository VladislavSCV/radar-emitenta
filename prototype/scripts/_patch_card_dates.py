"""Подтянуть source_date и факты дат из source_text (полная ISO)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from radar.dates import format_ru_datetime, pick_event_datetime  # noqa: E402

PATH = ROOT / "ui" / "cards.json"
_FIELD = re.compile(r"^(Дата выплаты|Дата реального исполнения|Дата дефолта):\s*(.+)$", re.M)


def main() -> int:
    cards = json.loads(PATH.read_text(encoding="utf-8"))
    for c in cards:
        text = c.get("source_text") or ""
        found = {m.group(1): m.group(2).strip() for m in _FIELD.finditer(text)}
        pay = found.get("Дата выплаты", "")
        real = found.get("Дата реального исполнения", "")
        default = found.get("Дата дефолта", "")
        full = pick_event_datetime(real, default, pay, c.get("source_date") or "")
        if full:
            c["source_date"] = full
        facts = c.get("post_facts") or []
        # убрать старые ключи дат, поставить актуальные
        drop = {"Дата по графику", "Когда узнали", "Время события (API)", "Реальное исполнение", "Дата дефолта (API)"}
        facts = [f for f in facts if f.get("k") not in drop]
        insert_at = 2
        new_rows = []
        if pay:
            new_rows.append({"k": "Дата по графику", "v": format_ru_datetime(pay)})
        if real:
            new_rows.append({"k": "Реальное исполнение", "v": format_ru_datetime(real)})
        if default:
            new_rows.append({"k": "Дата дефолта (API)", "v": format_ru_datetime(default)})
        if full:
            new_rows.append({"k": "Время события (API)", "v": format_ru_datetime(full)})
        facts[insert_at:insert_at] = new_rows
        c["post_facts"] = facts
    PATH.write_text(json.dumps(cards, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print("patched", len(cards), "cards")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
