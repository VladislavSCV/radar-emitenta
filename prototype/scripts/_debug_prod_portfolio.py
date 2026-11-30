"""Диагностика боевого портфеля без печати секретов."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.corpus import load_env
from radar.portfolio import InvestClient, money_float, _qty


def main() -> int:
    env = load_env(ROOT / ".env")
    client = InvestClient(env, force="prod")
    accounts = client.get_accounts()
    print(json.dumps({"n_accounts": len(accounts)}, ensure_ascii=False))
    for acc in accounts:
        aid = acc.get("id") or acc.get("accountId")
        meta = {
            "id_tail": str(aid)[-6:] if aid else None,
            "name": acc.get("name"),
            "type": acc.get("type"),
            "status": acc.get("status"),
            "accessLevel": acc.get("accessLevel"),
        }
        print(json.dumps({"account": meta}, ensure_ascii=False))
        if not aid:
            continue
        try:
            pf = client.get_portfolio(str(aid))
        except Exception as e:
            print(json.dumps({"portfolio_error": str(e)}, ensure_ascii=False))
            continue
        totals = {}
        for key in (
            "totalAmountPortfolio",
            "totalAmountBonds",
            "totalAmountShares",
            "totalAmountEtf",
            "totalAmountCurrencies",
            "totalAmountFutures",
            "totalAmountSp",
            "totalAmountOptions",
        ):
            totals[key] = money_float(pf.get(key))
        positions = pf.get("positions") or []
        types = {}
        sample = []
        for p in positions:
            itype = str(p.get("instrumentType") or p.get("instrument_type") or "?")
            types[itype] = types.get(itype, 0) + 1
            if len(sample) < 15:
                sample.append({
                    "type": itype,
                    "figi": (p.get("figi") or "")[:12],
                    "ticker": p.get("ticker"),
                    "qty": _qty(p.get("quantity")),
                    "blocked": _qty(p.get("blocked")),
                    "price": money_float(p.get("currentPrice")),
                    "nkd": money_float(p.get("currentNkd")),
                })
        print(json.dumps({
            "totals": totals,
            "n_positions": len(positions),
            "types": types,
            "sample": sample,
        }, ensure_ascii=False, indent=2))

        # also try GetPositions
        try:
            pos = client.call("OperationsService/GetPositions", {"accountId": str(aid)})
            print(json.dumps({
                "get_positions_keys": list(pos.keys()),
                "securities_n": len(pos.get("securities") or []),
                "bonds_n": len(pos.get("bonds") or []),
                "money_n": len(pos.get("money") or []),
                "securities_sample": [
                    {
                        "figi": (s.get("figi") or "")[:12],
                        "ticker": s.get("ticker"),
                        "balance": s.get("balance"),
                        "instrumentType": s.get("instrumentType"),
                    }
                    for s in (pos.get("securities") or [])[:10]
                ],
                "bonds_sample": (pos.get("bonds") or [])[:5],
            }, ensure_ascii=False, indent=2))
        except Exception as e:
            print(json.dumps({"get_positions_error": str(e)}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
