"""Посмотреть портфель: сначала боевой (T_INVEST_TOKEN), иначе sandbox."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.corpus import load_env  # noqa: E402
from radar.httpjson import ApiError  # noqa: E402
from radar.portfolio import InvestClient, load_cached_portfolio, sync_portfolio  # noqa: E402


def main() -> int:
    env = load_env(ROOT / ".env")
    cached = load_cached_portfolio()
    if cached:
        print(json.dumps({
            "cached": True,
            "mode": cached.get("mode"),
            "bonds_n": cached.get("bonds_n"),
            "portfolio_total_rub": cached.get("portfolio_total_rub"),
            "tickers": [b.get("ticker") for b in (cached.get("bonds") or [])[:20]],
        }, ensure_ascii=False, indent=2))

    force = "prod" if (env.get("T_INVEST_TOKEN") or "").strip() else "sandbox"
    client = InvestClient(env, force=force)
    try:
        client.require_token()
        accounts = client.get_accounts()
    except ApiError as e:
        print(json.dumps({"error": str(e), "mode": client.mode}, ensure_ascii=False))
        return 1

    print(json.dumps({
        "mode": client.mode,
        "host": client.base,
        "n_accounts": len(accounts),
        "accounts": [
            {"id": a.get("id") or a.get("accountId"), "name": a.get("name"), "type": a.get("type")}
            for a in accounts[:5]
        ],
    }, ensure_ascii=False, indent=2))

    if force == "prod":
        try:
            payload = sync_portfolio(client)
        except ApiError as e:
            print(json.dumps({"sync_error": str(e)}, ensure_ascii=False))
            return 1
        print(json.dumps({
            "synced": True,
            "bonds_n": payload.get("bonds_n"),
            "portfolio_total_rub": payload.get("portfolio_total_rub"),
            "bonds": [
                {"ticker": b.get("ticker"), "name": b.get("name"), "qty": b.get("qty"), "value_rub": b.get("value_rub")}
                for b in (payload.get("bonds") or [])[:20]
            ],
        }, ensure_ascii=False, indent=2))
        return 0

    if not accounts:
        print(json.dumps({"hint": "sandbox пуст; для боевого портфеля нужен T_INVEST_TOKEN"}, ensure_ascii=False))
        return 0
    aid = accounts[0].get("id") or accounts[0].get("accountId")
    try:
        portfolio = client.get_portfolio(str(aid))
    except ApiError as e:
        print(json.dumps({"portfolio_error": str(e)}, ensure_ascii=False))
        return 1
    positions = portfolio.get("positions") or []
    print(json.dumps({"n_positions": len(positions), "hint": "это sandbox; для боя — T_INVEST_TOKEN"}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
