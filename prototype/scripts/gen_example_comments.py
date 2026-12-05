"""Одноразовая генерация ИИ-примеров комментариев для ленты ui/cards.json.

Не боевой путь. Пишет в event_thread.comments по 3 реплики на карточку,
каждая с пометкой example=True (в UI помечается «пример · ИИ»).
Текст из модели; суммы/советы отфильтрованы narrate.draft_comments.

Запуск:
    PYTHONPATH=src .venv/bin/python scripts/gen_example_comments.py [--force]
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.card import Card  # noqa: E402
from radar.corpus import load_env  # noqa: E402
from radar.llm import RealLLMClient  # noqa: E402
from radar.narrate import draft_comments  # noqa: E402

CARDS = ROOT / "ui" / "cards.json"
ENV = ROOT / ".env"


def _cards_list(doc):
    if isinstance(doc, dict) and isinstance(doc.get("cards"), list):
        return doc["cards"]
    if isinstance(doc, list):
        return doc
    return []


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--force", action="store_true", help="перегенерировать, даже если примеры уже есть")
    args = ap.parse_args()

    env = load_env(ENV)
    client = RealLLMClient(env=env)
    if not getattr(client, "_key", ""):
        print("НЕТ КЛЮЧА LLM в .env — генерация невозможна", file=sys.stderr)
        return 2

    # Модель reasoning (deepseek-v32): при малом max_tokens весь лимит уходит
    # в reasoning_content, а content приходит null. Даём запас токенов.
    class _BigComplete:
        def __init__(self, base, max_tokens=2000):
            self._base = base
            self._mt = max_tokens

        def complete(self, system, user):
            return (self._base._chat(system, user, json_mode=False, max_tokens=self._mt) or "").strip()

    client = _BigComplete(client)

    doc = json.loads(CARDS.read_text(encoding="utf-8"))
    cards = _cards_list(doc)
    if not cards:
        print("в cards.json нет карточек", file=sys.stderr)
        return 2

    changed = 0
    for i, c in enumerate(cards):
        et = c.get("event_thread") or {}
        if not et.get("thread_key"):
            print(f"[skip] card {i}: нет event_thread.thread_key")
            continue
        if et.get("comments") and not args.force:
            print(f"[skip] card {i} ({c.get('ticker')}): примеры уже есть ({len(et['comments'])})")
            continue
        card = Card(
            instrument_name=c.get("instrument_name", ""),
            issuer_name=c.get("issuer_name", ""),
            headline=c.get("headline", ""),
            what_happened=c.get("what_happened", ""),
            quote=c.get("quote", ""),
        )
        rows = draft_comments(card, client)
        if not rows:
            print(f"[fail] card {i} ({c.get('ticker')}): модель не вернула реплики")
            continue
        et["comments"] = [
            {"author": r.get("author") or "Участник", "body": r.get("body") or "", "example": True}
            for r in rows[:3]
            if (r.get("body") or "").strip()
        ]
        c["event_thread"] = et
        changed += 1
        print(f"[ok] card {i} | ticker={c.get('ticker')} | {len(et['comments'])} реплик:")
        for r in et["comments"]:
            print(f"     - {r['author']}: {r['body']}")

    if changed:
        CARDS.write_text(json.dumps(doc, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        print(f"\nзаписано: {CARDS} (карточек обновлено: {changed})")
    else:
        print("\nнечего записывать")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
