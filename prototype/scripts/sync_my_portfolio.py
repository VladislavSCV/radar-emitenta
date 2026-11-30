"""Синхронизация боевого портфеля → data/my_portfolio.json.

Нужен readonly-токен T-Invest API (не sandbox):
  1. https://www.tbank.ru/invest/settings/
  2. Выпустить токен с правом «только чтение»
  3. В prototype/.env: T_INVEST_TOKEN=...

Песочничный токен боевой портфель не видит.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.corpus import load_env  # noqa: E402
from radar.httpjson import ApiError  # noqa: E402
from radar.portfolio import InvestClient, sync_portfolio, sync_portfolio_mcp, PORTFOLIO_PATH  # noqa: E402


def main() -> int:
    env = load_env(ROOT / ".env")
    force = "sandbox" if "--sandbox" in sys.argv else "prod"
    if force == "prod" and not (env.get("T_INVEST_TOKEN") or env.get("T_INVEST_PROD_TOKEN") or "").strip():
        print(json.dumps({
            "error": "нет T_INVEST_TOKEN",
            "how": "Выпустите readonly-токен в настройках Т-Инвестиций и добавьте в .env строку T_INVEST_TOKEN=...",
            "url": "https://www.tbank.ru/invest/settings/",
            "alt": "Либо вручную: скопируйте data/my_portfolio.example.json → data/my_portfolio.json и заполните свои облигации",
        }, ensure_ascii=False, indent=2))
        return 2

    client = InvestClient(env, force=force)
    source = "mcp"
    fallback_reason = None
    try:
        if force == "sandbox":
            raise ApiError("sandbox-sync просит REST песочницы, не боевой MCP")
        payload = sync_portfolio_mcp(env)
    except ApiError as e:
        fallback_reason = str(e)[:300]
        source = "rest"
        try:
            payload = sync_portfolio(client)
        except ApiError as rest_err:
            print(json.dumps({
                "error": str(rest_err)[:300],
                "mcp_error": fallback_reason,
                "position_source": "none",
                "mode": client.mode,
            }, ensure_ascii=False))
            return 1
        payload["position_source"] = "rest"

    slim = [
        {
            "ticker": b.get("ticker"),
            "name": b.get("name"),
            "qty": b.get("qty"),
            "value_rub": b.get("value_rub"),
            "isin": b.get("isin"),
        }
        for b in (payload.get("bonds") or [])[:30]
    ]
    fav_bonds = [
        {"ticker": f.get("ticker"), "name": f.get("name")}
        for f in (payload.get("favorites") or [])
        if "BOND" in str(f.get("instrument_type") or "").upper()
        or any(
            b.get("ticker") == f.get("ticker") and b.get("source") == "favorites"
            for b in (payload.get("bonds") or [])
        )
    ]
    print(json.dumps({
        "ok": True,
        "position_source": payload.get("position_source") or source,
        "mcp_fallback_reason": fallback_reason,
        "mode": payload.get("mode"),
        "host": payload.get("host"),
        "api": payload.get("api"),
        "path": str(PORTFOLIO_PATH),
        "portfolio_total_rub": payload.get("portfolio_total_rub"),
        "bonds_n": payload.get("bonds_n"),
        "favorites_bonds_n": payload.get("favorites_bonds_n"),
        "favorites_bonds": fav_bonds,
        "bond_positions": [b for b in slim if float(b.get("qty") or 0) > 0],
    }, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
