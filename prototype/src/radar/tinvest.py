"""T-Invest REST. Песочница — счета и заявки. События облигаций — боевой хост, если есть боевой токен."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Any

from .httpjson import ApiError, parse_json_or_sse, post_json, ssl_context
from .signals import payment_status_level, silent_drawdown

ROOT = Path(__file__).resolve().parents[2]

SANDBOX_REST = "https://sandbox-invest-public-api.tbank.ru/rest"
PROD_REST = "https://invest-public-api.tbank.ru/rest"
SVC = "tinkoff.public.invest.api.contract.v1"


def quotation_float(q: dict | None) -> float | None:
    if not q:
        return None
    units = q.get("units", 0)
    nano = q.get("nano", 0)
    try:
        return float(units) + float(nano) / 1_000_000_000
    except (TypeError, ValueError):
        return None


@dataclass
class InstrumentHit:
    name: str
    ticker: str
    figi: str
    uid: str
    isin: str
    instrument_type: str
    class_code: str
    raw: dict = field(default_factory=dict)


@dataclass
class BondEvent:
    instrument_id: str
    event_type: str
    execution: str
    pay_date: str
    real_pay_date: str
    default_date: str
    note: str
    level: str | None
    raw: dict = field(default_factory=dict)


@dataclass
class ShareDividend:
    amount: float | None
    currency: str
    payment_date: str
    declared_date: str
    last_buy_date: str
    record_date: str
    dividend_type: str
    close_price: float | None
    yield_value: float | None
    raw: dict = field(default_factory=dict)


def market_client(env: dict, timeout: float = 30.0) -> "SandboxClient":
    """GetBondEvents и свечи. Боевой REST с T_INVEST_TOKEN, иначе песочница."""
    prod = (env.get("T_INVEST_TOKEN") or env.get("T_INVEST_PROD_TOKEN") or "").strip()
    client = SandboxClient(env, timeout=timeout)
    if prod:
        client.token = prod
        client.base = PROD_REST
    return client


class SandboxClient:
    def __init__(self, env: dict, timeout: float = 30.0):
        self.token = (env.get("T_INVEST_SANDBOX_TOKEN") or env.get("INVEST_SANDBOX_TOKEN") or "").strip()
        self.base = (env.get("T_INVEST_REST_BASE") or SANDBOX_REST).rstrip("/")
        self.timeout = timeout
        self.ctx = ssl_context(env, extra_ca_dir=ROOT / "certs")

    def require_token(self) -> None:
        if not self.token:
            raise ApiError("нет T_INVEST_SANDBOX_TOKEN в .env")

    def call(self, service_method: str, body: dict | None = None) -> Any:
        self.require_token()
        url = f"{self.base}/{SVC}.{service_method}"
        headers = {
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Authorization": "Bearer " + self.token,
        }
        _, hdrs, raw = post_json(url, body or {}, headers, self.timeout, self.ctx)
        parsed = parse_json_or_sse(hdrs.get("content-type", ""), raw)
        if parsed is None:
            raise ApiError("пустой ответ")
        if isinstance(parsed, dict) and parsed.get("code") and parsed.get("message"):
            raise ApiError(str(parsed.get("message")), body=str(parsed)[:2000])
        return parsed

    def ping(self) -> dict:
        accounts = self.get_accounts()
        return {"ok": True, "accounts": len(accounts), "host": self.base}

    def get_accounts(self) -> list[dict]:
        data = self.call("UsersService/GetAccounts", {})
        return data.get("accounts") or []

    def open_account(self) -> str:
        data = self.call("SandboxService/OpenSandboxAccount", {})
        acc = data.get("accountId") or data.get("account_id") or ""
        if not acc:
            raise ApiError("песочница не вернула accountId")
        return acc

    def pay_in(self, account_id: str, units: int = 100_000) -> dict:
        return self.call("SandboxService/SandboxPayIn", {
            "accountId": account_id,
            "amount": {"currency": "rub", "units": str(units), "nano": 0},
        })

    def get_portfolio(self, account_id: str) -> dict:
        return self.call("OperationsService/GetPortfolio", {"accountId": account_id})

    def find_instruments(self, query: str, bonds_only: bool = True) -> list[InstrumentHit]:
        body: dict[str, Any] = {"query": query}
        if bonds_only:
            body["instrumentKind"] = "INSTRUMENT_TYPE_BOND"
        data = self.call("InstrumentsService/FindInstrument", body)
        hits = []
        for it in data.get("instruments") or []:
            hits.append(InstrumentHit(
                name=it.get("name") or "",
                ticker=it.get("ticker") or "",
                figi=it.get("figi") or "",
                uid=it.get("uid") or "",
                isin=it.get("isin") or "",
                instrument_type=it.get("instrumentType") or it.get("instrumentKind") or "",
                class_code=it.get("classCode") or "",
                raw=it,
            ))
        return hits

    def get_bond_events(self, instrument_id: str, event_type: str = "EVENT_TYPE_CPN",
                        days_back: int = 400, days_forward: int = 120) -> list[BondEvent]:
        now = datetime.now(timezone.utc)
        body = {
            "instrumentId": instrument_id,
            "type": event_type,
            "from": (now - timedelta(days=days_back)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": (now + timedelta(days=days_forward)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        data = self.call("InstrumentsService/GetBondEvents", body)
        out = []
        for ev in data.get("events") or []:
            execution = str(ev.get("execution") or "")
            out.append(BondEvent(
                instrument_id=str(ev.get("instrumentId") or instrument_id),
                event_type=str(ev.get("eventType") or event_type),
                execution=execution,
                pay_date=str(ev.get("payDate") or ""),
                real_pay_date=str(ev.get("realPayDate") or ""),
                default_date=str(ev.get("defaultDate") or ""),
                note=str(ev.get("note") or ""),
                level=payment_status_level(execution),
                raw=ev,
            ))
        return out

    def get_candles_close(self, instrument_id: str, days: int = 40) -> list[float]:
        now = datetime.now(timezone.utc)
        data = self.call("MarketDataService/GetCandles", {
            "instrumentId": instrument_id,
            "from": (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "interval": "CANDLE_INTERVAL_DAY",
        })
        closes = []
        for c in data.get("candles") or []:
            px = quotation_float(c.get("close"))
            if px is not None:
                closes.append(px)
        return closes

    def get_daily_candles(self, instrument_id: str, days: int = 15) -> list[tuple[str, float]]:
        """Дневные закрытия: (дата YYYY-MM-DD, цена)."""
        now = datetime.now(timezone.utc)
        data = self.call("MarketDataService/GetCandles", {
            "instrumentId": instrument_id,
            "from": (now - timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": now.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "interval": "CANDLE_INTERVAL_DAY",
        })
        out: list[tuple[str, float]] = []
        for candle in data.get("candles") or []:
            px = quotation_float(candle.get("close"))
            if px is None:
                continue
            day = str(candle.get("time") or "")[:10]
            out.append((day, px))
        return out

    def get_dividends(
        self,
        *,
        figi: str = "",
        instrument_id: str = "",
        days_back: int = 60,
        days_forward: int = 60,
    ) -> list[ShareDividend]:
        """Календарь дивидендов. Фильтр API — по record_date."""
        now = datetime.now(timezone.utc)
        body: dict[str, Any] = {
            "from": (now - timedelta(days=days_back)).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "to": (now + timedelta(days=days_forward)).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }
        if figi:
            body["figi"] = figi
        if instrument_id:
            body["instrumentId"] = instrument_id
        if not figi and not instrument_id:
            return []
        data = self.call("InstrumentsService/GetDividends", body)
        out: list[ShareDividend] = []
        for row in data.get("dividends") or []:
            net = row.get("dividendNet") or row.get("dividend_net") or {}
            amount = quotation_float(net)
            if amount is None and isinstance(net, dict):
                try:
                    amount = float(net.get("units") or 0) + float(net.get("nano") or 0) / 1_000_000_000
                except (TypeError, ValueError):
                    amount = None
            out.append(ShareDividend(
                amount=amount,
                currency=str(net.get("currency") or "rub"),
                payment_date=str(row.get("paymentDate") or row.get("payment_date") or ""),
                declared_date=str(row.get("declaredDate") or row.get("declared_date") or ""),
                last_buy_date=str(row.get("lastBuyDate") or row.get("last_buy_date") or ""),
                record_date=str(row.get("recordDate") or row.get("record_date") or ""),
                dividend_type=str(row.get("dividendType") or row.get("dividend_type") or ""),
                close_price=quotation_float(row.get("closePrice") or row.get("close_price")),
                yield_value=quotation_float(row.get("yieldValue") or row.get("yield_value")),
                raw=row,
            ))
        return out

    def post_order(self, account_id: str, instrument_id: str, direction: str,
                   quantity: int = 1, dry_run: bool = True) -> dict:
        direction = direction.upper()
        if direction in {"SELL", "ORDER_DIRECTION_SELL"}:
            d = "ORDER_DIRECTION_SELL"
        elif direction in {"BUY", "ORDER_DIRECTION_BUY"}:
            d = "ORDER_DIRECTION_BUY"
        else:
            raise ApiError("direction: buy или sell")
        payload = {
            "instrumentId": instrument_id,
            "quantity": str(quantity),
            "direction": d,
            "accountId": account_id,
            "orderType": "ORDER_TYPE_MARKET",
        }
        if dry_run:
            return {"dry_run": True, "would_post": payload,
                    "note": "Заявку подтверждает клиент. Без --execute в песочницу ничего не уходит."}
        return {"dry_run": False, "response": self.call("OrdersService/PostOrder", payload)}


def screen_instrument(client: SandboxClient, query: str) -> dict:
    """Поиск бумаги, купоны/оферты, TD/D, тихая просадка."""
    hits = client.find_instruments(query)
    if not hits:
        return {"query": query, "error": "инструмент не найден"}
    hit = hits[0]
    iid = hit.uid or hit.figi
    cpn = client.get_bond_events(iid, "EVENT_TYPE_CPN")
    try:
        call = client.get_bond_events(iid, "EVENT_TYPE_CALL")
    except ApiError:
        call = []
    td = [e for e in cpn if e.level == "red"]
    prices = client.get_candles_close(iid)
    dd = silent_drawdown(prices)
    return {
        "query": query,
        "instrument": {
            "name": hit.name, "ticker": hit.ticker, "figi": hit.figi,
            "uid": hit.uid, "isin": hit.isin,
        },
        "coupon_events": len(cpn),
        "call_events": len(call),
        "payment_alerts": [
            {"execution": e.execution, "pay_date": e.pay_date,
             "default_date": e.default_date, "note": e.note}
            for e in td
        ],
        "drawdown": {
            "triggered": dd.triggered, "drop": round(dd.drop, 4),
            "level": dd.level, "last": dd.last, "lookback_max": dd.lookback_max,
            "n_closes": len(prices),
        },
        "next_call": [{"pay_date": e.pay_date, "note": e.note} for e in call[:5]],
    }


def ensure_funded_account(client: SandboxClient) -> str:
    accounts = client.get_accounts()
    if accounts:
        acc_id = accounts[0].get("id") or accounts[0].get("accountId") or ""
        if acc_id:
            return acc_id
    acc_id = client.open_account()
    client.pay_in(acc_id)
    return acc_id
