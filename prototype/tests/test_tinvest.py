import json

from radar.httpjson import ApiError, parse_json_or_sse
from radar.issuer_mcp import handle
from radar.signals import payment_status_level
from radar.tinvest import BondEvent, SandboxClient, quotation_float


def test_quotation():
    assert quotation_float({"units": "101", "nano": 500000000}) == 101.5


def test_parse_sse_json():
    raw = b'data: {"jsonrpc":"2.0","result":{"ok":true}}\n\n'
    assert parse_json_or_sse("text/event-stream", raw)["result"]["ok"] is True


def test_mcp_initialize_and_check_issuer(tmp_path, monkeypatch):
    from radar import issuer_mcp
    cards = [{
        "issuer_name": "ООО Северный Лизинг-Синтетика",
        "instrument_name": "БО-01",
        "level": "red",
        "event_type": "payment_default",
        "headline": "Выплата не исполнена",
        "quote": "не исполнил",
        "source_url": "synthetic://1",
        "source_date": "2026-11-10",
        "deadline": None,
        "unknown": [],
        "verified": True,
    }, {
        "issuer_name": "Другой",
        "verified": True,
        "event_type": "offer",
        "headline": "оферта",
        "quote": "оферта",
    }]
    path = tmp_path / "cards.json"
    path.write_text(json.dumps(cards, ensure_ascii=False), encoding="utf-8")
    monkeypatch.setattr(issuer_mcp, "_cards_path", lambda: path)

    init = handle({"jsonrpc": "2.0", "id": 1, "method": "initialize",
                   "params": {"protocolVersion": "2025-03-26", "capabilities": {},
                              "clientInfo": {"name": "t"}}})
    assert init["result"]["serverInfo"]["name"] == "radar-emitenta"
    tools = handle({"jsonrpc": "2.0", "id": 2, "method": "tools/list", "params": {}})
    names = {t["name"] for t in tools["result"]["tools"]}
    assert names == {"check_issuer", "list_verified_events"}

    call = handle({"jsonrpc": "2.0", "id": 3, "method": "tools/call",
                   "params": {"name": "check_issuer", "arguments": {"issuer": "Лизинг"}}})
    payload = json.loads(call["result"]["content"][0]["text"])
    assert payload["n_verified"] == 1
    assert payload["events"][0]["quote"] == "не исполнил"

    none = handle({"jsonrpc": "2.0", "id": 4, "method": "notifications/initialized"})
    assert none is None


def test_sandbox_without_token():
    try:
        SandboxClient({}).ping()
        assert False
    except ApiError as e:
        assert "TOKEN" in str(e)


def test_bond_event_td_level():
    e = BondEvent("x", "EVENT_TYPE_CPN", "TD", "2026-11-19", "", "", "", payment_status_level("TD"))
    assert e.level == "red"
