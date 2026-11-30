"""Upgrade portfolio module: all open accounts + GetFavorites bonds."""
from pathlib import Path

p = Path(__file__).resolve().parents[1] / "src" / "radar" / "portfolio.py"
text = p.read_text(encoding="utf-8")

# patch get_accounts usage inside sync — replace whole sync_portfolio and add favorites helpers
start = text.find("def sync_portfolio(")
end = text.find("def lookup_holding(")
if start < 0 or end < 0:
    raise SystemExit("markers missing")

new = r'''def sync_favorites(client: InvestClient) -> list[dict[str, Any]]:
    data = client.call("InstrumentsService/GetFavorites", {})
    out = []
    for it in data.get("favoriteInstruments") or []:
        itype = str(it.get("instrumentType") or "")
        kind = str(it.get("instrumentKind") or "")
        if "bond" not in itype.lower() and not kind.endswith("BOND"):
            continue
        out.append({
            "ticker": str(it.get("ticker") or ""),
            "name": str(it.get("name") or ""),
            "figi": str(it.get("figi") or ""),
            "uid": str(it.get("uid") or ""),
            "isin": str(it.get("isin") or ""),
            "instrument_type": itype or kind,
        })
    return out


def sync_portfolio(client: InvestClient) -> dict[str, Any]:
    """Тянет открытые счета + GetPortfolio + Избранное (облигации)."""
    client.require_token()
    raw = client.call("UsersService/GetAccounts", {"status": "ACCOUNT_STATUS_ALL"})
    accounts = raw.get("accounts") or []
    bonds: list[dict[str, Any]] = []
    total_rub = 0.0
    accounts_meta = []

    for acc in accounts:
        status = str(acc.get("status") or "")
        if status and status not in {"ACCOUNT_STATUS_OPEN", "ACCOUNT_STATUS_NEW"}:
            accounts_meta.append({
                "id": acc.get("id") or acc.get("accountId"),
                "name": acc.get("name") or "",
                "type": acc.get("type") or "",
                "status": status,
                "skipped": True,
            })
            continue
        aid = acc.get("id") or acc.get("accountId")
        if not aid:
            continue
        accounts_meta.append({
            "id": aid,
            "name": acc.get("name") or acc.get("type") or "",
            "type": acc.get("type") or "",
            "status": status,
        })
        try:
            portfolio = client.get_portfolio(str(aid))
        except ApiError as e:
            accounts_meta[-1]["error"] = str(e)
            continue

        mv = money_float(portfolio.get("totalAmountPortfolio"))
        if mv is not None:
            total_rub += mv

        for p in portfolio.get("positions") or []:
            itype = str(p.get("instrumentType") or p.get("instrument_type") or "")
            figi = str(p.get("figi") or "")
            if not figi:
                continue
            qty = _qty(p.get("quantity"))
            if qty <= 0:
                continue

            bond = {}
            inst = {}
            is_bond = "bond" in itype.lower() or itype in {"INSTRUMENT_TYPE_BOND", "bond"}
            if not is_bond:
                try:
                    bond = client.get_bond_by_figi(figi)
                    is_bond = bool(bond)
                except ApiError:
                    continue
            else:
                try:
                    bond = client.get_bond_by_figi(figi)
                except ApiError:
                    try:
                        inst = client.get_instrument_by_figi(figi)
                    except ApiError:
                        continue

            if not is_bond and not bond:
                continue

            ticker = str(bond.get("ticker") or inst.get("ticker") or p.get("ticker") or "")
            name = str(bond.get("name") or inst.get("name") or "")
            uid = str(bond.get("uid") or inst.get("uid") or "")
            isin = str(bond.get("isin") or inst.get("isin") or "")
            face = 1000.0
            nom = bond.get("nominal")
            if isinstance(nom, dict):
                face = quotation_float(nom) or money_float(nom) or 1000.0
            elif nom:
                try:
                    face = float(nom)
                except (TypeError, ValueError):
                    face = 1000.0

            px = money_float(p.get("currentPrice"))
            nkd = money_float(p.get("currentNkd"))
            if px is not None and face:
                if px < 500:
                    value = qty * face * (px / 100.0) + qty * (nkd or 0)
                    price_pct = px
                else:
                    value = qty * px
                    price_pct = None
            else:
                value = qty * face
                price_pct = None

            bonds.append({
                "account_id": str(aid),
                "ticker": ticker,
                "name": name,
                "figi": figi,
                "uid": uid,
                "isin": isin,
                "qty": qty,
                "face": face,
                "current_price_pct": price_pct,
                "nkd": nkd,
                "value_rub": round(value, 2),
                "coupon_rub": 0.0,
                "source": "portfolio",
            })

    favorites = []
    try:
        favorites = sync_favorites(client)
    except ApiError as e:
        favorites = []
        fav_error = str(e)
    else:
        fav_error = None

    # дополнить bond-список бумагами из Избранного без позиции
    held_figi = {b.get("figi") for b in bonds if b.get("figi")}
    held_isin = {b.get("isin") for b in bonds if b.get("isin")}
    for f in favorites:
        if f.get("figi") in held_figi or (f.get("isin") and f.get("isin") in held_isin):
            # mark existing
            for b in bonds:
                if b.get("figi") == f.get("figi") or (f.get("isin") and b.get("isin") == f.get("isin")):
                    b["in_favorites"] = True
            continue
        bonds.append({
            "account_id": "",
            "ticker": f.get("ticker") or "",
            "name": f.get("name") or "",
            "figi": f.get("figi") or "",
            "uid": f.get("uid") or "",
            "isin": f.get("isin") or "",
            "qty": 0,
            "face": 1000,
            "current_price_pct": None,
            "nkd": None,
            "value_rub": 0,
            "coupon_rub": 0.0,
            "source": "favorites",
            "in_favorites": True,
        })

    if total_rub <= 0:
        total_rub = sum(float(b.get("value_rub") or 0) for b in bonds if float(b.get("qty") or 0) > 0)

    payload = {
        "mode": client.mode,
        "host": client.base,
        "synced": True,
        "accounts": accounts_meta,
        "portfolio_total_rub": round(total_rub, 2),
        "bonds_n": len([b for b in bonds if float(b.get("qty") or 0) > 0]),
        "favorites_bonds_n": len(favorites),
        "favorites_error": fav_error,
        "bonds": bonds,
        "favorites": favorites,
    }
    PORTFOLIO_PATH.parent.mkdir(parents=True, exist_ok=True)
    PORTFOLIO_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


'''

text = text[:start] + new + text[end:]

# upgrade lookup_holding to also return favorites watch
old_lookup = '''def lookup_holding(ticker: str, issuer: str = "", instrument: str = "") -> tuple[BondHolding | None, float]:
    """Найти позицию + total портфеля из кэша."""
    data = load_cached_portfolio()
    if not data:
        return None, 0.0
    total = float(data.get("portfolio_total_rub") or 0)
    idx = holdings_index(data)
    keys = [
        (ticker or "").upper(),
        (instrument or "").upper(),
        (issuer or "").upper(),
    ]
    for k in keys:
        if not k:
            continue
        if k in idx:
            return idx[k], total
        for name, h in idx.items():
            if k in name or name in k:
                return h, total
    return None, total
'''

new_lookup = '''def lookup_holding(ticker: str, issuer: str = "", instrument: str = "") -> tuple[BondHolding | None, float]:
    """Найти позицию / избранное + total портфеля из кэша."""
    data = load_cached_portfolio()
    if not data:
        return None, 0.0
    total = float(data.get("portfolio_total_rub") or 0)
    idx = holdings_index(data)
    keys = [
        (ticker or "").upper(),
        (instrument or "").upper(),
        (issuer or "").upper(),
    ]
    for k in keys:
        if not k:
            continue
        if k in idx:
            return idx[k], total
        for name, h in idx.items():
            if k in name or name in k:
                return h, total
    return None, total


def lookup_meta(ticker: str, issuer: str = "", instrument: str = "") -> dict[str, Any]:
    """Расширенный поиск: позиция или только Избранное."""
    data = load_cached_portfolio() or {}
    h, total = lookup_holding(ticker, issuer, instrument)
    if h and h.qty > 0:
        return {"holding": h, "total": total, "in_portfolio": True, "in_favorites": True}
    # favorites-only match
    keys = [(ticker or "").upper(), (instrument or "").upper(), (issuer or "").upper()]
    for f in data.get("favorites") or []:
        blob = " ".join([str(f.get("ticker") or ""), str(f.get("name") or ""), str(f.get("isin") or "")]).upper()
        if any(k and k in blob for k in keys):
            watch = BondHolding(
                ticker=str(f.get("ticker") or ""),
                name=str(f.get("name") or ""),
                figi=str(f.get("figi") or ""),
                uid=str(f.get("uid") or ""),
                isin=str(f.get("isin") or ""),
                qty=0,
                face=1000,
                current_price_pct=None,
                nkd=None,
                value_rub=0,
                coupon_rub=0,
            )
            return {"holding": watch, "total": total, "in_portfolio": False, "in_favorites": True}
    if h:
        return {"holding": h, "total": total, "in_portfolio": False, "in_favorites": True}
    return {"holding": None, "total": total, "in_portfolio": False, "in_favorites": False}
'''

if old_lookup not in text:
    raise SystemExit("lookup not found")
text = text.replace(old_lookup, new_lookup, 1)
p.write_text(text, encoding="utf-8")
print("portfolio upgraded")
