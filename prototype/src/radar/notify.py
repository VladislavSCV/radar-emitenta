"""Короткий пуш в Telegram. Без токена прогон не падает."""
from __future__ import annotations

import json
import urllib.request
from urllib.parse import quote


def card_open_url(site: str, key: str) -> str:
    """Ссылка из пуша: сразу разбор этой бумаги, не макет телефона."""
    base = (site or "https://t-invest-radar.duckdns.org").rstrip("/")
    return f"{base}/index.html?open={quote(key or '', safe='')}"


def push_text(card_name: str, headline: str, quote: str = "") -> str:
    text = f"Радар эмитента\n{card_name}\n{headline}"
    fragment = " ".join((quote or "").split())
    if fragment:
        text += f"\n«{fragment}»"
    return text


def send_telegram(env: dict, text: str, *, button_url: str = "") -> dict:
    token = (env.get("TELEGRAM_BOT_TOKEN") or "").strip()
    chat = (env.get("TELEGRAM_CHAT_ID") or "").strip()
    if not token or not chat:
        return {"ok": False, "skipped": "нет TELEGRAM_BOT_TOKEN или TELEGRAM_CHAT_ID"}
    payload: dict = {
        "chat_id": chat,
        "text": text[:3500],
        "disable_web_page_preview": True,
    }
    if button_url.startswith("https://"):
        payload["reply_markup"] = {
            "inline_keyboard": [[{"text": "Открыть разбор", "url": button_url}]],
        }
    req = urllib.request.Request(
        f"https://api.telegram.org/bot{token}/sendMessage",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=20) as resp:
            body = json.loads(resp.read().decode("utf-8"))
        return {"ok": bool(body.get("ok")), "open_url": button_url}
    except Exception as e:
        return {"ok": False, "error": str(e)[:180], "open_url": button_url}
