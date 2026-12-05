"""Боевой / синхронизированный портфель для персонализации (как в проде)."""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any

from .httpjson import ApiError
from .tinvest import PROD_REST, SANDBOX_REST, SVC, quotation_float, SandboxClient

ROOT = Path(__file__).resolve().parents[2]
PORTFOLIO_PATH = ROOT / "data" / "my_portfolio.json"


@dataclass
class BondHolding:
    ticker: str
    name: str
    figi: str
    uid: str
    isin: str
    qty: float
    face: float
    current_price_pct: float | None
    nkd: float | None
    value_rub: float
    coupon_rub: float  # оценка ближайшего купона на 1 бумагу; 0 если неизвестно


def mcp_number(v: Any) -> float | None:
    """Число из MCP: plain, строка или {value} / {units,nano}."""
    if v is None or v is False:
        return None
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)):
        return float(v)
    if isinstance(v, str):
        try:
            return float(v.replace(",", ".").replace(" ", ""))
        except ValueError:
            return None
    if isinstance(v, dict):
        if "value" in v and v.get("value") not in (None, ""):
            return mcp_number(v.get("value"))
        if "units" in v or "nano" in v:
            try:
                return float(v.get("units") or 0) + float(v.get("nano") or 0) / 1_000_000_000
            except (TypeError, ValueError):
                return None
    return None


def money_float(m: dict | None) -> float | None:
    if not m:
        return None
    # MoneyValue: units + nano + currency
    try:
        return float(m.get("units", 0)) + float(m.get("nano", 0)) / 1_000_000_000
    except (TypeError, ValueError):
        return None


class InvestClient(SandboxClient):
    """Тот же REST-клиент: sandbox или боевой хост по токену."""

    def __init__(self, env: dict, timeout: float = 30.0, force: str | None = None):
        prod_token = (env.get("T_INVEST_TOKEN") or env.get("T_INVEST_PROD_TOKEN") or "").strip()
        sand_token = (env.get("T_INVEST_SANDBOX_TOKEN") or env.get("INVEST_SANDBOX_TOKEN") or "").strip()
        base_override = (env.get("T_INVEST_REST_BASE") or "").strip()

        if force == "prod" or (force is None and prod_token and not base_override.startswith("https://sandbox")):
            token = prod_token or sand_token
            base = base_override or PROD_REST
            self.mode = "prod"
        else:
            token = sand_token or prod_token
            base = base_override or SANDBOX_REST
            self.mode = "sandbox"

        # parent reads sandbox token keys — set after
        super().__init__(env, timeout=timeout)
        self.token = token
        self.base = base.rstrip("/")

    def require_token(self) -> None:
        if not self.token:
            raise ApiError(
                "нет T_INVEST_TOKEN (боевой readonly) или T_INVEST_SANDBOX_TOKEN в .env"
            )

    def get_instrument_by_figi(self, figi: str) -> dict:
        data = self.call("InstrumentsService/GetInstrumentBy", {
            "idType": "INSTRUMENT_ID_TYPE_FIGI",
            "id": figi,
        })
        return data.get("instrument") or {}

    def get_bond_by_figi(self, figi: str) -> dict:
        data = self.call("InstrumentsService/BondBy", {
            "idType": "INSTRUMENT_ID_TYPE_FIGI",
            "id": figi,
        })
        return data.get("instrument") or {}


def _qty(q: dict | None) -> float:
    v = quotation_float(q)
    return float(v or 0)


def load_cached_portfolio(path: Path | None = None) -> dict[str, Any] | None:
    """Кэш портфеля. Путь можно переопределить через ``RADAR_PORTFOLIO_PATH``.

    Это разделяет боевой кэш (``data/my_portfolio.json``) и демо-портфель для жюри
    (``data/demo_portfolio.json``): демо-прогоны НЕ должны затирать/засорять
    боевой кэш и подмешивать демо-позиции в реальные карточки.
    """
    if path is None:
        override = (os.environ.get("RADAR_PORTFOLIO_PATH") or "").strip()
        path = Path(override) if override else PORTFOLIO_PATH
    if not path.is_file():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def holdings_index(data: dict[str, Any] | None) -> dict[str, BondHolding]:
    """ticker / name upper → holding."""
    out: dict[str, BondHolding] = {}
    if not data:
        return out
    for raw in data.get("bonds") or []:
        h = BondHolding(
            ticker=str(raw.get("ticker") or ""),
            name=str(raw.get("name") or ""),
            figi=str(raw.get("figi") or ""),
            uid=str(raw.get("uid") or ""),
            isin=str(raw.get("isin") or ""),
            qty=float(raw.get("qty") or 0),
            face=float(raw.get("face") or 1000),
            current_price_pct=(float(raw["current_price_pct"]) if raw.get("current_price_pct") is not None else None),
            nkd=(float(raw["nkd"]) if raw.get("nkd") is not None else None),
            value_rub=float(raw.get("value_rub") or 0),
            coupon_rub=float(raw.get("coupon_rub") or 0),
        )
        if h.ticker:
            out[h.ticker.upper()] = h
        if h.name:
            out[h.name.upper()] = h
            # short name without series
            short = h.name.split()[0].upper()
            out.setdefault(short, h)
    return out


def sync_favorites(client: InvestClient) -> list[dict[str, Any]]:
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
        "position_source": "rest",
        "api": "REST UsersService/GetAccounts + OperationsService/GetPortfolio + InstrumentsService/GetFavorites",
    }
    PORTFOLIO_PATH.parent.mkdir(parents=True, exist_ok=True)
    PORTFOLIO_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


_CASH_TICKERS = {"RUB000UTSTOM", "USD000UTSTOM", "EUR000UTSTOM"}
_BOND_CLASS = {"TQOB", "TQCB", "TQOD", "TQOE", "TQIR", "TQRD", "TQOY"}


def _is_bond_kind(*labels: str) -> bool:
    blob = " ".join(labels).upper()
    return "BOND" in blob


def _is_bond_position(p: dict[str, Any]) -> bool:
    ticker = str(p.get("ticker") or "")
    if ticker in _CASH_TICKERS:
        return False
    if _is_bond_kind(str(p.get("instrumentType") or ""), str(p.get("instrumentKind") or "")):
        return True
    return str(p.get("classCode") or "").upper() in _BOND_CLASS


def _moex_isin_for_ticker(ticker: str) -> str:
    """ISIN по тикеру через публичный MOEX ISS. Пустая строка, если не нашли.

    Нужен, потому что MCP invest_get_favorite_instruments не отдаёт ISIN,
    а профиль алертов матчится именно по ISIN.
    """
    t = (ticker or "").strip()
    if not t:
        return ""
    try:
        import urllib.parse

        from .disclosure_feed import MOEX_SEARCH, _http_get

        _, _, text = _http_get(MOEX_SEARCH.format(q=urllib.parse.quote(t)))
        j = json.loads(text or "{}")
    except Exception:
        return ""
    cols = j.get("securities", {}).get("columns", [])
    data = j.get("securities", {}).get("data", [])
    idx = {c: i for i, c in enumerate(cols)}
    for row in data:
        if "secid" in idx and str(row[idx["secid"]]).upper() == t.upper():
            isin = str(row[idx["isin"]]) if "isin" in idx else ""
            if isin:
                return isin
    return ""


def sync_portfolio_mcp(env: dict[str, str]) -> dict[str, Any]:
    """Боевой портфель и избранное через MCP Т-Инвестиций.

    Инструменты: invest_list_accounts, invest_get_portfolio (responseView FULL),
    invest_get_favorite_instruments. Идентификаторы счетов в файл не пишем.
    """
    from .tinvest_mcp import PROD_MCP, TInvestMCP

    token = (env.get("T_INVEST_TOKEN") or env.get("T_INVEST_PROD_TOKEN") or "").strip()
    if not token:
        raise ApiError("нет T_INVEST_TOKEN для боевого MCP")
    mcp = TInvestMCP(env, url=PROD_MCP, token=token)
    mcp.initialize()

    accounts_raw = mcp.call_json("invest_list_accounts", {"status": "ACCOUNT_STATUS_OPEN"})
    accounts = accounts_raw.get("accounts") if isinstance(accounts_raw, dict) else None
    if not isinstance(accounts, list):
        raise ApiError("MCP invest_list_accounts: нет списка счетов")

    brokers = [
        a for a in accounts
        if isinstance(a, dict) and str(a.get("type") or "") in {
            "ACCOUNT_TYPE_TINKOFF",
            "ACCOUNT_TYPE_TINKOFF_IIS",
        } and a.get("id")
    ]
    bonds: list[dict[str, Any]] = []
    accounts_meta = []
    total_rub = 0.0

    for acc in brokers:
        aid = str(acc["id"])
        portfolio = mcp.call_json("invest_get_portfolio", {
            "accountId": aid,
            "responseView": ["FULL"],
        })
        if not isinstance(portfolio, dict):
            raise ApiError("MCP invest_get_portfolio: не объект")
        acc_total = mcp_number(portfolio.get("totalAmountPortfolio")) or 0.0
        bonds_rub = mcp_number(portfolio.get("totalAmountBonds")) or 0.0
        total_rub += acc_total
        accounts_meta.append({
            "name": acc.get("name") or "",
            "type": acc.get("type") or "",
            "status": acc.get("status") or "ACCOUNT_STATUS_OPEN",
            "total_rub": round(acc_total, 2),
            "bonds_rub": round(bonds_rub, 2),
        })
        for p in portfolio.get("positions") or []:
            if not isinstance(p, dict) or not _is_bond_position(p):
                continue
            qty = mcp_number(p.get("quantity")) or 0.0
            if qty <= 0:
                continue
            px = mcp_number(p.get("currentPrice"))
            nkd = mcp_number(p.get("currentNkd"))
            value = None
            if px is not None:
                value = qty * px + qty * (nkd or 0.0)
            bonds.append({
                "account_name": acc.get("name") or "",
                "ticker": str(p.get("ticker") or ""),
                "name": str(p.get("name") or p.get("instrumentName") or ""),
                "figi": str(p.get("figi") or ""),
                "uid": str(p.get("instrumentUid") or p.get("uid") or ""),
                "isin": str(p.get("isin") or ""),
                "qty": qty,
                "face": mcp_number(p.get("nominal")) or 0.0,
                "current_price_pct": None,
                "nkd": nkd,
                "value_rub": round(value, 2) if value is not None else 0.0,
                "value_known": value is not None,
                "coupon_rub": 0.0,
                "source": "portfolio",
                "class_code": str(p.get("classCode") or ""),
            })

    fav_raw = mcp.call_json("invest_get_favorite_instruments", {})
    fav_items = fav_raw.get("favoriteInstruments") if isinstance(fav_raw, dict) else None
    if not isinstance(fav_items, list):
        raise ApiError("MCP invest_get_favorite_instruments: нет списка")

    favorites: list[dict[str, Any]] = []
    for it in fav_items:
        if not isinstance(it, dict):
            continue
        favorites.append({
            "ticker": str(it.get("ticker") or ""),
            "name": str(it.get("name") or ""),
            "figi": str(it.get("figi") or ""),
            "uid": str(it.get("uid") or it.get("instrumentUid") or ""),
            "isin": str(it.get("isin") or ""),
            "instrument_type": str(it.get("instrumentKind") or it.get("instrumentType") or ""),
            "class_code": str(it.get("classCode") or ""),
        })

    bond_fav = [f for f in favorites if _is_bond_kind(f.get("instrument_type") or "")]
    held_tickers = {b.get("ticker") for b in bonds if b.get("ticker")}
    held_figi = {b.get("figi") for b in bonds if b.get("figi")}
    for f in bond_fav:
        match = None
        for b in bonds:
            if (f.get("figi") and b.get("figi") == f.get("figi")) or (
                f.get("ticker") and b.get("ticker") == f.get("ticker")
            ):
                match = b
                break
        if match is not None or f.get("ticker") in held_tickers or (f.get("figi") and f.get("figi") in held_figi):
            if match is not None:
                match["in_favorites"] = True
            continue
        bonds.append({
            "account_name": "",
            "ticker": f.get("ticker") or "",
            "name": f.get("name") or "",
            "figi": f.get("figi") or "",
            "uid": f.get("uid") or "",
            "isin": f.get("isin") or "",
            "qty": 0,
            "face": 0.0,
            "current_price_pct": None,
            "nkd": None,
            "value_rub": 0,
            "value_known": False,
            "coupon_rub": 0.0,
            "source": "favorites",
            "in_favorites": True,
            "class_code": f.get("class_code") or "",
        })

    # Добор ISIN для бумаг, где MCP его не отдал (избранное/позиции): по тикеру через MOEX ISS.
    _isin_cache: dict[str, str] = {}
    for b in bonds:
        if not str(b.get("isin") or "").strip() and b.get("ticker"):
            tk = str(b["ticker"]).strip()
            if tk not in _isin_cache:
                _isin_cache[tk] = _moex_isin_for_ticker(tk)
            if _isin_cache[tk]:
                b["isin"] = _isin_cache[tk]

    payload = {
        "mode": "prod",
        "host": PROD_MCP,
        "synced": True,
        "position_source": "mcp",
        "api": "MCP invest_list_accounts + invest_get_portfolio + invest_get_favorite_instruments",
        "accounts": accounts_meta,
        "portfolio_total_rub": round(total_rub, 2),
        "bonds_n": len([b for b in bonds if float(b.get("qty") or 0) > 0]),
        "favorites_n": len(favorites),
        "favorites_bonds_n": len(bond_fav),
        "favorites_error": None,
        "bonds": bonds,
        "favorites": favorites,
    }
    PORTFOLIO_PATH.parent.mkdir(parents=True, exist_ok=True)
    PORTFOLIO_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def lookup_holding(ticker: str, issuer: str = "", instrument: str = "") -> tuple[BondHolding | None, float]:
    """Найти позицию / избранное + total портфеля из кэша."""
    data = load_cached_portfolio()
    if not data:
        return None, 0.0
    total = float(data.get("portfolio_total_rub") or 0)
    idx = holdings_index(data)
    keys = [k for k in (
        (ticker or "").upper(),
        (instrument or "").upper(),
        (issuer or "").upper(),
    ) if k]
    best: BondHolding | None = None
    best_score = 0
    for k in keys:
        if k in idx:
            score = 1000 + len(k)
            if score > best_score:
                best, best_score = idx[k], score
        for name, h in idx.items():
            if k == name:
                score = 1000 + len(k)
            elif len(k) >= 6 and (k in name or name in k):
                score = len(k)
            else:
                continue
            if score > best_score:
                best, best_score = h, score
    return best, total


def lookup_meta(ticker: str, issuer: str = "", instrument: str = "") -> dict[str, Any]:
    """Расширенный поиск: позиция или только Избранное."""
    data = load_cached_portfolio() or {}
    src = str(data.get("position_source") or "")
    h, total = lookup_holding(ticker, issuer, instrument)
    if h and h.qty > 0:
        return {
            "holding": h, "total": total, "in_portfolio": True,
            "in_favorites": True, "position_source": src, "value_known": bool(h.value_rub),
        }
    # favorites-only match
    keys = [k for k in ((ticker or "").upper(), (instrument or "").upper(), (issuer or "").upper()) if k]
    best_fav = None
    best_score = 0
    for f in data.get("favorites") or []:
        kind = str(f.get("instrument_type") or "")
        if kind and "BOND" not in kind.upper():
            continue
        tick = str(f.get("ticker") or "").upper()
        name = str(f.get("name") or "").upper()
        isin = str(f.get("isin") or "").upper()
        score = 0
        for k in keys:
            if k == tick or k == name or (isin and k == isin):
                score = max(score, 1000 + len(k))
            elif len(k) >= 6 and (k in name or name in k or k in tick):
                score = max(score, len(k))
        if score > best_score:
            best_fav, best_score = f, score
    if best_fav is not None:
        f = best_fav
        watch = BondHolding(
            ticker=str(f.get("ticker") or ""),
            name=str(f.get("name") or ""),
            figi=str(f.get("figi") or ""),
            uid=str(f.get("uid") or ""),
            isin=str(f.get("isin") or ""),
            qty=0,
            face=0,
            current_price_pct=None,
            nkd=None,
            value_rub=0,
            coupon_rub=0,
        )
        return {
            "holding": watch, "total": total, "in_portfolio": False,
            "in_favorites": True, "position_source": src, "value_known": False,
        }
    if h:
        return {
            "holding": h, "total": total, "in_portfolio": False,
            "in_favorites": True, "position_source": src, "value_known": False,
        }
    return {
        "holding": None, "total": total, "in_portfolio": False,
        "in_favorites": False, "position_source": src, "value_known": False,
    }
