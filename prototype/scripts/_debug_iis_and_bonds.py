import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from radar.corpus import load_env
from radar.portfolio import InvestClient, money_float, _qty

env = load_env(ROOT / ".env")
client = InvestClient(env, force="prod")
data = client.call("UsersService/GetAccounts", {"status": "ACCOUNT_STATUS_ALL"})
accounts = data.get("accounts") or []
for acc in accounts:
    aid = acc.get("id") or acc.get("accountId")
    print(json.dumps({
        "name": acc.get("name"),
        "type": acc.get("type"),
        "status": acc.get("status"),
        "id_tail": str(aid)[-6:],
    }, ensure_ascii=False))
    if not aid:
        continue
    try:
        pf = client.get_portfolio(str(aid))
    except Exception as e:
        print("  portfolio_err", e)
        continue
    positions = pf.get("positions") or []
    print(json.dumps({
        "total": money_float(pf.get("totalAmountPortfolio")),
        "bonds": money_float(pf.get("totalAmountBonds")),
        "shares": money_float(pf.get("totalAmountShares")),
        "n_pos": len(positions),
        "types": {},
    }, ensure_ascii=False))
    types = {}
    bonds = []
    for p in positions:
        t = str(p.get("instrumentType") or "?")
        types[t] = types.get(t, 0) + 1
        if "bond" in t.lower():
            bonds.append({
                "figi": p.get("figi"),
                "ticker": p.get("ticker"),
                "qty": _qty(p.get("quantity")),
                "price": money_float(p.get("currentPrice")),
            })
    print("  types", types)
    print("  bonds_sample", json.dumps(bonds[:10], ensure_ascii=False))

fav = client.call("InstrumentsService/GetFavorites", {})
items = fav.get("favoriteInstruments") or []
bond_favs = [x for x in items if "bond" in str(x.get("instrumentType") or "").lower() or str(x.get("instrumentKind") or "").endswith("BOND")]
print(json.dumps({
    "favorites_total": len(items),
    "favorites_bonds": len(bond_favs),
    "bond_tickers": [{"ticker": x.get("ticker"), "name": x.get("name"), "isin": x.get("isin")} for x in bond_favs[:30]],
}, ensure_ascii=False, indent=2))
