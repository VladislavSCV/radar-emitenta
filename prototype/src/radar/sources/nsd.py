"""API NSD / GetNews (nsddata.ru). Нужен API-ключ или JWT тестового доступа."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from pathlib import Path

from ..corpus import Message
from ..httpjson import ApiError, ssl_context

ROOT = Path(__file__).resolve().parents[3]
BASE = "https://nsddata.ru/api_v2"


class NsdClient:
    def __init__(self, env: dict, timeout: float = 40.0):
        self.env = env
        self.timeout = timeout
        self.ctx = ssl_context(env, extra_ca_dir=ROOT / "certs")
        self.api_key = (
            env.get("NSD_API_KEY")
            or env.get("NSDATA_API_KEY")
            or env.get("API_NSD_KEY")
            or ""
        ).strip()
        self.jwt = (
            env.get("NSD_JWT")
            or env.get("NSDATA_JWT")
            or env.get("NSD_TOKEN")
            or ""
        ).strip()

    def require_auth(self) -> None:
        if not self.api_key and not self.jwt:
            raise ApiError("нет NSD_API_KEY / NSD_JWT в .env")

    def _get(self, resource: str, params: dict | None = None) -> Any:
        self.require_auth()
        p = dict(params or {})
        if self.api_key:
            p.setdefault("apikey", self.api_key)
        p.setdefault("limit", 10)
        url = f"{BASE}/get/{resource}?{urllib.parse.urlencode(p)}"
        headers = {"User-Agent": "radar-emitenta/0.1", "Accept": "application/json"}
        if self.jwt:
            headers["Authorization"] = "Bearer " + self.jwt
        req = urllib.request.Request(url, headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:500]
            raise ApiError(f"NSD HTTP {e.code}", status=e.code, body=body) from e
        except urllib.error.URLError as e:
            raise ApiError(f"NSD сеть: {e.reason}") from e

    def news(self, limit: int = 10) -> list[dict]:
        data = self._get("news", {"limit": limit})
        if isinstance(data, list):
            return data
        if isinstance(data, dict):
            for k in ("data", "items", "news", "result"):
                if isinstance(data.get(k), list):
                    return data[k]
        return []


_TAG = re.compile(r"<[^>]+>")


def news_to_messages(items: list[dict]) -> list[Message]:
    out: list[Message] = []
    for i, it in enumerate(items):
        title = str(it.get("title_ru") or it.get("title") or "").strip()
        body = str(it.get("body_ru") or it.get("announce_ru") or it.get("body") or "").strip()
        body = _TAG.sub(" ", body)
        body = re.sub(r"\s+", " ", body).strip()
        text = (title + "\n" + body).strip()
        if not text:
            continue
        link = ""
        data = it.get("data") if isinstance(it.get("data"), dict) else {}
        if isinstance(data, dict):
            link = str(data.get("link") or "")
        out.append(Message(
            issuer=str(it.get("ca_type") or "НРД"),
            published_at=str(it.get("pub_date") or it.get("news_date") or "")[:10],
            source_url=link or f"nsd://news/{it.get('id') or i}",
            text=text,
            index=len(out),
        ))
    return out


def nsd_status(env: dict) -> dict:
    client = NsdClient(env)
    if not client.api_key and not client.jwt:
        return {
            "ok": False,
            "auth_configured": False,
            "note": "Нужен NSD_API_KEY или NSD_JWT (тест до 14 дней на nsddata.ru).",
        }
    try:
        items = client.news(3)
        return {
            "ok": True,
            "auth_configured": True,
            "news": len(items),
            "sample_title": (items[0].get("title_ru") if items else None),
        }
    except ApiError as e:
        return {
            "ok": False,
            "auth_configured": True,
            "error": str(e),
            "status": e.status,
            "body": e.body[:300],
        }
