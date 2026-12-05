"""Наш MCP-сервер (stdio): check_issuer для ИИ-агентов. Сделок нет."""
from __future__ import annotations

import json
import sys
from pathlib import Path

from .pipeline import ROOT

SERVER_INFO = {"name": "radar-emitenta", "version": "0.1.0"}
PROTOCOL = "2025-03-26"

TOOLS = [
    {
        "name": "check_issuer",
        "description": (
            "Сводка по эмитенту облигаций: только события с проверенной цитатой, "
            "уровень (red/yellow/info), дедлайн. Не рекомендация и не кредитный рейтинг."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "issuer": {"type": "string", "description": "Название эмитента или бумаги"},
            },
            "required": ["issuer"],
        },
    },
    {
        "name": "list_verified_events",
        "description": "Список подтверждённых карточек из последнего прогона конвейера.",
        "inputSchema": {"type": "object", "properties": {}},
    },
]


def _cards_path() -> Path:
    return ROOT / "ui" / "cards.json"


def load_cards() -> list[dict]:
    p = _cards_path()
    if not p.is_file():
        return []
    data = json.loads(p.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []


def _public(card: dict) -> dict:
    return {
        "issuer_name": card.get("issuer_name"),
        "instrument_name": card.get("instrument_name"),
        "level": card.get("level"),
        "event_type": card.get("event_type"),
        "headline": card.get("headline"),
        "quote": card.get("quote"),
        "source_url": card.get("source_url"),
        "source_date": card.get("source_date"),
        "deadline": card.get("deadline"),
        "unknown": card.get("unknown") or [],
        "verified": card.get("verified"),
    }


def check_issuer(issuer: str) -> dict:
    q = (issuer or "").strip().lower()
    cards = load_cards()
    hits = []
    for c in cards:
        blob = f"{c.get('issuer_name','')} {c.get('instrument_name','')}".lower()
        if q and q in blob:
            hits.append(c)
    verified = [_public(c) for c in hits if c.get("verified")]
    skipped = sum(1 for c in hits if not c.get("verified"))
    return {
        "issuer_query": issuer,
        "n_verified": len(verified),
        "unverified_skipped": skipped,
        "events": verified,
        "disclaimer": (
            "Информация, не индивидуальная инвестиционная рекомендация. "
            "Нет проверенной цитаты — нет факта."
        ),
    }


def list_verified_events() -> dict:
    cards = [c for c in load_cards() if c.get("verified") and c.get("event_type") not in (None, "none")]
    return {"n": len(cards), "events": [_public(c) for c in cards]}


# ── публичные хелперы для demo_mcp.py ──
def _match_issuer(card: dict, issuer_query: str) -> bool:
    """Совпадение карточки с запросом эмитента (нечёткий поиск)."""
    q = (issuer_query or "").strip().lower()
    if not q:
        return False
    blob = f"{card.get('issuer_name','')} {card.get('instrument_name','')} {card.get('ticker','')}".lower()
    return q in blob


def _card_summary(card: dict) -> dict:
    """Краткая сводка карточки для вывода."""
    return {
        "issuer": card.get("issuer_name"),
        "instrument": card.get("instrument_name"),
        "ticker": card.get("ticker"),
        "level": card.get("level"),
        "level_label": card.get("level_label"),
        "event_type": card.get("event_type"),
        "headline": card.get("headline"),
        "quote": (card.get("quote") or "")[:200],
        "source_url": card.get("source_url"),
        "source_date": card.get("source_date"),
        "verified": card.get("verified"),
    }


def _result_text(obj: dict) -> dict:
    text = json.dumps(obj, ensure_ascii=False, indent=2)
    return {"content": [{"type": "text", "text": text}], "structuredContent": obj}


def handle(msg: dict) -> dict | None:
    method = msg.get("method")
    mid = msg.get("id")
    params = msg.get("params") or {}
    if method == "initialize":
        return {"jsonrpc": "2.0", "id": mid, "result": {
            "protocolVersion": PROTOCOL,
            "capabilities": {"tools": {}},
            "serverInfo": SERVER_INFO,
        }}
    if method == "notifications/initialized" or method == "notifications/cancelled":
        return None
    if method == "ping":
        return {"jsonrpc": "2.0", "id": mid, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": mid, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name")
        args = params.get("arguments") or {}
        if name == "check_issuer":
            return {"jsonrpc": "2.0", "id": mid, "result": _result_text(check_issuer(str(args.get("issuer") or "")))}
        if name == "list_verified_events":
            return {"jsonrpc": "2.0", "id": mid, "result": _result_text(list_verified_events())}
        return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown tool {name}"}}
    if mid is None:
        return None
    return {"jsonrpc": "2.0", "id": mid, "error": {"code": -32601, "message": f"unknown method {method}"}}


def _read_message(stdin) -> dict | None:
    """JSON-RPC: либо Content-Length (LSP), либо одна JSON-строка."""
    header = b""
    while True:
        line = stdin.readline()
        if not line:
            return None
        if line in (b"\r\n", b"\n"):
            break
        header += line
        if header.lstrip()[:1] == b"{":
            return json.loads(header.decode("utf-8"))
    if b"Content-Length:" in header or b"content-length:" in header.lower():
        n = 0
        for raw in header.decode("utf-8", errors="replace").splitlines():
            if raw.lower().startswith("content-length:"):
                n = int(raw.split(":", 1)[1].strip())
        body = stdin.read(n)
        if not body:
            return None
        return json.loads(body.decode("utf-8"))
    rest = stdin.readline()
    if not rest:
        return None
    return json.loads(rest.decode("utf-8"))


def _write_message(stdout, msg: dict) -> None:
    data = json.dumps(msg, ensure_ascii=False).encode("utf-8")
    stdout.write(f"Content-Length: {len(data)}\r\n\r\n".encode("ascii") + data)
    stdout.flush()


def serve_stdio() -> int:
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    while True:
        try:
            msg = _read_message(stdin)
        except json.JSONDecodeError:
            continue
        if msg is None:
            return 0
        reply = handle(msg)
        if reply is not None:
            _write_message(stdout, reply)
