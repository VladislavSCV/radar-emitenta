"""Настоящий Web Push: VAPID-конфиг, хранилище подписок и отправка через pywebpush.

Ключи VAPID живут только в .env (gitignored):
  VAPID_PUBLIC_KEY      — base64url неразжатой EC-точки (applicationServerKey на клиенте)
  VAPID_PRIVATE_KEY_B64 — base64(PEM) приватного ключа (в чат/логи не выводим)
  VAPID_SUBJECT         — mailto:... или https://...

Подписки браузеров — в data/push_subscriptions.json (в git не кладём).
"""
from __future__ import annotations

import base64
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .pipeline import ROOT

SUBS_PATH = ROOT / "data" / "push_subscriptions.json"
ALERTS_PATH = ROOT / "ui" / "alerts.json"
MUTES_PATH = ROOT / "data" / "push_mutes.json"


def _utc() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


# ── VAPID ─────────────────────────────────────────────────────────────


def vapid_config(env: dict[str, str]) -> dict[str, str]:
    return {
        "public_key": (env.get("VAPID_PUBLIC_KEY") or "").strip(),
        "private_key_b64": (env.get("VAPID_PRIVATE_KEY_B64") or "").strip(),
        "subject": (env.get("VAPID_SUBJECT") or "mailto:radar@t-invest-radar.duckdns.org").strip(),
    }


def public_config(env: dict[str, str]) -> dict[str, Any]:
    """Что можно отдать клиенту: публичный ключ и флаг готовности. Без секретов."""
    cfg = vapid_config(env)
    enabled = bool(cfg["public_key"] and cfg["private_key_b64"])
    return {
        "enabled": enabled,
        "publicKey": cfg["public_key"],
        "subject": cfg["subject"],
        "subscriptions": len(load_subscriptions()),
        "muted": sorted(load_mutes()),
    }


def _private_pem(env: dict[str, str]) -> str:
    cfg = vapid_config(env)
    if not cfg["private_key_b64"]:
        raise RuntimeError("VAPID_PRIVATE_KEY_B64 отсутствует в .env")
    return base64.b64decode(cfg["private_key_b64"]).decode("ascii")


# ── Хранилище подписок ────────────────────────────────────────────────


def load_subscriptions(path: Path = SUBS_PATH) -> list[dict[str, Any]]:
    if not path.is_file():
        return []
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return []
    return data if isinstance(data, list) else []


def save_subscription(sub: dict[str, Any], path: Path = SUBS_PATH) -> dict[str, Any]:
    endpoint = str(sub.get("endpoint") or "").strip()
    if not endpoint:
        raise ValueError("subscription.endpoint обязателен")
    keys = sub.get("keys") or {}
    if not (keys.get("p256dh") and keys.get("auth")):
        raise ValueError("subscription.keys.p256dh/auth обязательны")
    record = {
        "endpoint": endpoint,
        "keys": {"p256dh": str(keys["p256dh"]), "auth": str(keys["auth"])},
        "ua": str(sub.get("ua") or "")[:200],
        "created_utc": _utc(),
    }
    subs = [s for s in load_subscriptions(path) if s.get("endpoint") != endpoint]
    subs.append(record)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(subs, ensure_ascii=False, indent=2), encoding="utf-8")
    return record


def remove_subscription(endpoint: str, path: Path = SUBS_PATH) -> bool:
    subs = load_subscriptions(path)
    kept = [s for s in subs if s.get("endpoint") != endpoint]
    if len(kept) != len(subs):
        path.write_text(json.dumps(kept, ensure_ascii=False, indent=2), encoding="utf-8")
        return True
    return False


# ── «Заглушённые» бумаги: не слать push по этим тикерам ────────────────
# Один профиль (личный сигнал), поэтому список глобальный. Хранится в data/.


def load_mutes(path: Path = MUTES_PATH) -> set[str]:
    if not path.is_file():
        return set()
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return set()
    if isinstance(data, dict):
        data = data.get("muted") or []
    if not isinstance(data, list):
        return set()
    return {str(t).strip().upper() for t in data if str(t).strip()}


def save_mutes(tickers, path: Path = MUTES_PATH) -> list[str]:
    vals = sorted({str(t).strip().upper() for t in tickers if str(t).strip()})
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"muted": vals}, ensure_ascii=False, indent=2), encoding="utf-8")
    return vals


def set_mute(ticker: str, muted: bool, path: Path = MUTES_PATH) -> list[str]:
    t = str(ticker or "").strip().upper()
    if not t:
        raise ValueError("ticker обязателен")
    cur = load_mutes(path)
    if muted:
        cur.add(t)
    else:
        cur.discard(t)
    return save_mutes(cur, path)


# ── Payload из алерта ─────────────────────────────────────────────────


def payload_from_alert(alert: dict[str, Any]) -> dict[str, Any]:
    note = alert.get("notification") or {}
    card = alert.get("card") or {}
    alert_id = alert.get("id")
    src = card.get("source_url") or alert.get("source_url") or ""
    if alert.get("demo"):
        # ДЕМО не открываем наружу — ведём в само приложение с пометкой demo
        url = "./?demo=1"
    elif alert_id:
        url = "./?pushalert=" + str(alert_id)
    else:
        url = src or "./"
    return {
        "title": note.get("title") or ("Радар · " + str(alert.get("issuer") or "Раскрытие")),
        "body": note.get("body") or (alert.get("headline") or alert.get("event_type") or "Новое событие по вашей бумаге"),
        "url": url,
        "tag": "radar-alert-" + str(alert_id or "demo"),
        "alert_id": alert_id,
        "demo": bool(alert.get("demo")),
    }


def default_payload() -> dict[str, Any]:
    """Реальный алерт из ui/alerts.json, иначе ДЕМО-заготовка. Для тестовой отправки."""
    try:
        data = json.loads(ALERTS_PATH.read_text(encoding="utf-8"))
    except Exception:
        data = {}
    alerts = data.get("alerts") or []
    if alerts:
        return payload_from_alert(alerts[0])
    if data.get("demo_fallback"):
        return payload_from_alert(data["demo_fallback"])
    return {
        "title": "Радар · Тестовый push",
        "body": "Проверка канала Web Push. Это техническое уведомление.",
        "url": "./?demo=1",
        "tag": "radar-test",
        "alert_id": None,
        "demo": True,
    }


def payload_from_card(card: Any, url: str = "") -> dict[str, Any]:
    """Payload для пуша прямо из карточки Card (живой путь watch)."""
    ticker = str(getattr(card, "ticker", "") or "").upper()
    name = (
        getattr(card, "instrument_name", "")
        or getattr(card, "issuer_name", "")
        or ticker
        or "Раскрытие"
    )
    title = getattr(card, "push_title", "") or ("Радар · " + name)
    body = (
        getattr(card, "push_body", "")
        or getattr(card, "headline", "")
        or "Новое событие по вашей бумаге"
    )
    return {
        "title": title,
        "body": body,
        "url": url or "./",
        "tag": "radar-" + (ticker or "card"),
        "alert_id": None,
        "demo": False,
    }


# ── Отправка ──────────────────────────────────────────────────────────


def _vapid_object(env: dict[str, str]):
    """Vapid-объект из приватного ключа. pywebpush принимает его напрямую."""
    from py_vapid import Vapid

    return Vapid.from_pem(_private_pem(env).encode("ascii"))


def _send_one(subscription: dict[str, Any], payload: dict[str, Any], env: dict[str, str]) -> int:
    from pywebpush import webpush

    subject = vapid_config(env)["subject"]
    resp = webpush(
        subscription_info={
            "endpoint": subscription["endpoint"],
            "keys": subscription["keys"],
        },
        data=json.dumps(payload, ensure_ascii=False),
        vapid_private_key=_vapid_object(env),
        vapid_claims={"sub": subject},
        content_encoding="aes128gcm",
        timeout=15,
    )
    return int(getattr(resp, "status_code", 200) or 200)


def send_to_all(payload: dict[str, Any], env: dict[str, str], path: Path = SUBS_PATH) -> dict[str, Any]:
    """Отправить пуш всем подпискам. 404/410 (протухшие) удаляем. Секреты не логируем."""
    from pywebpush import WebPushException

    subs = load_subscriptions(path)
    sent = failed = pruned = 0
    errors: list[str] = []
    for s in subs:
        try:
            _send_one(s, payload, env)
            sent += 1
        except WebPushException as e:  # noqa: PERF203
            status = getattr(getattr(e, "response", None), "status_code", None)
            if status in (404, 410):
                remove_subscription(str(s.get("endpoint")), path)
                pruned += 1
            else:
                failed += 1
                errors.append(f"HTTP {status}" if status else "webpush_error")
        except Exception as e:  # noqa: BLE001
            failed += 1
            errors.append(type(e).__name__)
    return {
        "total": len(subs),
        "sent": sent,
        "failed": failed,
        "pruned": pruned,
        "errors": errors[:5],
    }


# ── Доставка новых раскрытий (центр раскрытий → Web Push) ──────────────


def _alert_dedup_key(alert: dict[str, Any]) -> str:
    """Стабильный ключ дедупа: message_id раскрытия, иначе — хэш ключевых полей."""
    aid = alert.get("id")
    if aid:
        return "disclosure:" + str(aid)
    raw = "|".join(str(alert.get(k) or "") for k in ("issuer", "date", "event_type", "headline"))
    return "disclosure:" + hashlib.sha256(raw.encode("utf-8")).hexdigest()[:24]


def deliver_new_alerts(
    alerts: list[dict[str, Any]],
    env: dict[str, str],
    store=None,
    channel: str = "webpush_disclosure",
    dry_run: bool = False,
) -> list[dict[str, Any]]:
    """Web Push по НОВЫМ verified-раскрытиям red/yellow, с дедупом и мьютом.

    Правила (честность и уважение внимания):
    - demo / не verified / не red-yellow — НЕ шлём;
    - все бумаги из `matched` замьючены — НЕ шлём;
    - этот `message_id` уже отправляли (notices[channel]) — НЕ повторяем;
    - dry_run=True — только отчёт, без отправки и без записи в notices.
    """
    from .store import open_store

    own_store = store is None
    if store is None:
        store = open_store()
    muted = load_mutes()
    report: list[dict[str, Any]] = []
    try:
        for a in alerts or []:
            aid = a.get("id")
            if a.get("demo"):
                report.append({"id": aid, "skipped": "demo"})
                continue
            if not a.get("verified") or a.get("level") not in {"red", "yellow"}:
                report.append({"id": aid, "skipped": "not_verified_red_yellow"})
                continue
            matched = a.get("matched") or []
            tickers = [str(m.get("ticker") or "").strip().upper()
                       for m in matched if str(m.get("ticker") or "").strip()]
            if tickers and all(t in muted for t in tickers):
                report.append({"id": aid, "skipped": "muted", "tickers": tickers})
                continue
            key = _alert_dedup_key(a)
            if store.notice_sent(key, channel):
                report.append({"id": aid, "skipped": "already_sent"})
                continue
            if dry_run:
                report.append({
                    "id": aid,
                    "would_send": True,
                    "paper": (matched[0].get("ticker") if matched else None),
                    "title": (a.get("notification") or {}).get("title"),
                })
                continue
            payload = payload_from_alert(a)
            try:
                res = send_to_all(payload, env)
            except Exception as e:  # noqa: BLE001
                report.append({"id": aid, "ok": False, "error": type(e).__name__})
                continue
            sent = int(res.get("sent") or 0)
            if sent > 0:
                store.mark_notice(key, channel)
            report.append({"id": aid, "ok": sent > 0, "sent": sent,
                           "total": res.get("total"), "failed": res.get("failed")})
    finally:
        if own_store:
            try:
                store.close()
            except Exception:  # noqa: BLE001
                pass
    return report
