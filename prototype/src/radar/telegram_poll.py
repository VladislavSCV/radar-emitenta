"""Долгий опрос Telegram. Отвечает только в заданный чат."""
from __future__ import annotations

import json
import socket
import urllib.error
import urllib.request
from pathlib import Path

from .notify import send_telegram
from .telegram_demo import command_name, send_demo

_orig = socket.getaddrinfo


def _ipv4(host, port, family=0, type=0, proto=0, flags=0):
    rows = _orig(host, port, socket.AF_INET, type, proto, flags)
    return rows or _orig(host, port, family, type, proto, flags)


socket.getaddrinfo = _ipv4


def _redact(text: str) -> str:
    out = text or ""
    if "/bot" in out:
        head, _, tail = out.partition("/bot")
        rest = tail.split("/", 1)[-1] if "/" in tail else ""
        out = head + "/bot[redacted]/" + rest
    return out[:180]


def get_updates(token: str, offset: int) -> list[dict]:
    payload = json.dumps({
        "timeout": 25,
        "offset": offset,
        "allowed_updates": ["message"],
    }).encode("utf-8")
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/getUpdates",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=35) as resp:
        body = json.loads(resp.read().decode("utf-8"))
    return body.get("result") or []


def handle_message(env: dict, message: dict, cards_path: Path) -> str:
    expected = (env.get("TELEGRAM_CHAT_ID") or "").strip()
    chat = str((message.get("chat") or {}).get("id") or "")
    if not expected or chat != expected:
        return "ignore"
    cmd = command_name(message.get("text") or "")
    if cmd == "/start":
        send_telegram(env, "Радар на связи. Команда /demo или /signal показывает сигнал.")
        return "start"
    if cmd in {"/demo", "/signal"}:
        result = send_demo(env, cards_path)
        return "demo" if result.get("ok") else "demo-fail"
    return "skip"


def poll_forever(env: dict, cards_path: Path) -> None:
    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    if not token or not (env.get("TELEGRAM_CHAT_ID") or "").strip():
        print(json.dumps({"ok": False, "error": "нет TELEGRAM_BOT_TOKEN или TELEGRAM_CHAT_ID"}, ensure_ascii=False))
        return
    offset = 0
    while True:
        try:
            updates = get_updates(token, offset)
        except Exception as exc:
            print(json.dumps({"ok": False, "error": _redact(str(exc))}, ensure_ascii=False))
            import time
            time.sleep(5)
            continue
        for update in updates:
            offset = int(update.get("update_id") or offset) + 1
            message = update.get("message") or {}
            kind = handle_message(env, message, cards_path)
            print(json.dumps({"update": offset - 1, "kind": kind}, ensure_ascii=False))
