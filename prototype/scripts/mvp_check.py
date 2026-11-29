"""Quick MVP readiness check + public pack for QR."""
from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.pipeline import evaluate, run  # noqa: E402
from radar.llm import choose_client  # noqa: E402
from radar.corpus import load_env  # noqa: E402


def main() -> int:
    env = load_env(ROOT / ".env")
    cards = run(ROOT / "data" / "synthetic_corpus.txt", choose_client(env, "keyword"))
    metrics = evaluate(cards)
    cards_path = ROOT / "ui" / "cards.json"
    data = json.loads(cards_path.read_text(encoding="utf-8")) if cards_path.exists() else []
    live_prices = sum(1 for c in data if (c.get("price_series") or {}).get("source"))
    print(json.dumps({
        "tests": "run separately",
        "eval_keyword": metrics,
        "cards_json_n": len(data),
        "cards_with_live_prices": live_prices,
        "serve": "http://127.0.0.1:8765/",
        "mvp_core_ok": bool(metrics.get("quote_ok") and metrics.get("fabric_ok")),
    }, ensure_ascii=False, indent=2))
    return 0 if metrics.get("quote_ok") and metrics.get("fabric_ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
