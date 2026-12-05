#!/usr/bin/env python3
"""MCP-сценарий для жюри: «Claude Desktop → check_issuer → ответ».

Показывает не просто вызов, а сценарий: пользователь спрашивает перед покупкой,
ИИ-агент банка дёргает наш MCP-инструмент check_issuer и получает сводку.

Запуск:
    python scripts/mcp_scenario.py
    python scripts/mcp_scenario.py --issuer "Монополия"
    python scripts/mcp_scenario.py --issuer "МГКЛ" --json

Работает на ui/cards.json (последний прогон). Побочных эффектов нет.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.issuer_mcp import check_issuer  # noqa: E402

LEVEL_RU = {"red": "Важно", "yellow": "Внимание", "info": "К сведению"}


def render(issuer: str) -> str:
    res = check_issuer(issuer)
    events = res.get("events") or []
    lines = []
    lines.append("=" * 68)
    lines.append("  MCP-СЦЕНАРИЙ · Claude Desktop → radar.check_issuer")
    lines.append("=" * 68)
    lines.append("")
    lines.append(f"🧑 Пользователь: Проверь эмитента «{issuer}» перед покупкой.")
    lines.append("")
    lines.append("🤖 Claude (думает): у меня подключён MCP-сервер radar-emitenta.")
    lines.append("   Вызываю инструмент check_issuer.")
    lines.append("")
    lines.append("   → tool_call  check_issuer({\"issuer\": \"" + issuer + "\"})")
    lines.append("   ← result     MCP 2025-03-26 · stdio")
    lines.append("")
    if not events:
        lines.append("🤖 Claude: По этому эмитенту подтверждённых событий нет.")
        lines.append("   Это не значит «всё хорошо» — значит, в ленте раскрытий пусто.")
    else:
        lines.append(f"🤖 Claude: Нашёл подтверждённых событий: {len(events)}.")
        for ev in events:
            lvl = LEVEL_RU.get(ev.get("level"), ev.get("level"))
            lines.append("")
            lines.append(f"   • [{lvl}] {ev.get('headline')}")
            lines.append(f"     Бумага: {ev.get('instrument_name') or ev.get('issuer_name')}")
            quote = (ev.get("quote") or "").strip()
            if quote:
                lines.append(f"     Цитата (проверена кодом): «{quote[:160]}»")
            if ev.get("source_url"):
                lines.append(f"     Источник: {ev.get('source_url')}")
        lines.append("")
        lines.append("🤖 Claude: Это информация, а не индивидуальная инвестиционная")
        lines.append("   рекомендация. Решение — за вами. Нет цитаты — нет факта.")
    lines.append("")
    lines.append("-" * 68)
    lines.append("Тот же результат доступен ИИ-агентам банка через MCP (stdio).")
    lines.append("Запуск сервера: python run.py mcp")
    lines.append("Проверка:       python scripts/demo_mcp.py")
    lines.append("=" * 68)
    return "\n".join(lines)


def main() -> int:
    p = argparse.ArgumentParser(description="MCP check_issuer сценарий для жюри")
    p.add_argument("--issuer", default="Монополия")
    p.add_argument("--json", action="store_true")
    args = p.parse_args()
    if args.json:
        print(json.dumps(check_issuer(args.issuer), ensure_ascii=False, indent=2))
        return 0
    print(render(args.issuer))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
