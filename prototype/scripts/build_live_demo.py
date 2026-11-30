"""Собрать карточки тем же прогоном, что и агент: python run.py watch."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.agent import watch_once  # noqa: E402
from radar.corpus import load_env  # noqa: E402


def main() -> int:
    result = watch_once(env=load_env(ROOT / ".env"))
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
