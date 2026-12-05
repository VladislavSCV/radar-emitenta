#!/usr/bin/env python3
"""Демо MCP check_issuer — для показа жюри за 15 секунд.

Использование:
    python scripts/demo_mcp.py          # локально, через stdio
    python scripts/demo_mcp.py --json   # вывести только JSON (для слайда)

Показывает: check_issuer("МГКЛ") → результат → «этот же результат доступен ИИ-агентам через MCP»
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.issuer_mcp import _cards_path, _match_issuer, _card_summary  # noqa: E402


def main() -> int:
    import argparse
    p = argparse.ArgumentParser(description="MCP check_issuer demo for jury")
    p.add_argument("--json", action="store_true", help="вывести только JSON")
    p.add_argument("--issuer", default="МГКЛ", help="эмитент для проверки")
    args = p.parse_args()

    cards_path = _cards_path()
    if not cards_path.is_file():
        result = {"error": "cards.json не найден — запустите python run.py demo"}
        if args.json:
            print(json.dumps(result, ensure_ascii=False, indent=2))
        else:
            print("❌ cards.json не найден. Запустите: python run.py demo")
        return 1

    cards = json.loads(cards_path.read_text(encoding="utf-8"))
    issuer = args.issuer
    matched = [c for c in cards if _match_issuer(c, issuer)]

    if not matched:
        result = {
            "issuer": issuer,
            "events": [],
            "note": "событий по этому эмитенту не найдено в cards.json",
        }
    else:
        result = {
            "issuer": issuer,
            "events": [_card_summary(c) for c in matched],
            "total": len(matched),
            "red": sum(1 for c in matched if c.get("level") == "red"),
            "yellow": sum(1 for c in matched if c.get("level") == "yellow"),
            "verified_count": sum(1 for c in matched if c.get("verified")),
        }

    mcp_info = {
        "tool": "check_issuer",
        "mcp_server": "radar-emitenta v0.1.0",
        "protocol": "MCP 2025-03-26 (stdio)",
        "description": (
            "ИИ-агенты Т-Банка могут вызывать check_issuer через MCP "
            "и получать ту же сводку без нашего UI. "
            "Это мост между нашим анализом и агентами банка."
        ),
        **result,
    }

    if args.json:
        print(json.dumps(mcp_info, ensure_ascii=False, indent=2))
        return 0

    print("=" * 64)
    print("🧠  MCP check_issuer — ДЕМО ДЛЯ ЖЮРИ")
    print("=" * 64)
    print()
    print(f"Запрос: check_issuer(issuer=\"{issuer}\")")
    print(f"Сервер: {mcp_info['mcp_server']}")
    print(f"Протокол: {mcp_info['protocol']}")
    print()
    print(f"Результат: {len(matched)} событий")
    if matched:
        print(f"  🔴 красных: {mcp_info['red']}")
        print(f"  🟡 жёлтых: {mcp_info['yellow']}")
        print(f"  ✅ проверенных цитат: {mcp_info['verified_count']}")
        print()
        for i, ev in enumerate(mcp_info["events"], 1):
            print(f"  {i}. [{ev['level']}] {ev['headline']}")
            print(f"     📎 {ev.get('quote', '')[:120]}")
            print()
    else:
        print("  (событий не найдено — это нормально для не-дефолтного эмитента)")
    print("-" * 64)
    print("Этот же результат доступен ИИ-агентам банка через MCP (stdio).")
    print("Команда для запуска: python run.py mcp")
    print()
    print("Для слайда: python scripts/demo_mcp.py --json")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
