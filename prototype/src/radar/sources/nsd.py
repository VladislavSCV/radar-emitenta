"""API NSD / GetNews (nsddata.ru). Нужен API-ключ или JWT тестового доступа."""
from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass, field
from typing import Any

from pathlib import Path

from ..corpus import Message
from ..httpjson import ApiError, ssl_context

ROOT = Path(__file__).resolve().parents[3]
BASE = "https://nsddata.ru/api_v2"
_TAG = re.compile(r"<[^>]+>")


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

    @property
    def configured(self) -> bool:
        return bool(self.api_key or self.jwt)

    def require_auth(self) -> None:
        if not self.configured:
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


@dataclass
class NsdMessage:
    """Сообщение GetNews + поля для матчинга и dedupe."""

    issuer: str
    published_at: str
    source_url: str
    text: str
    index: int
    nsd_id: str = ""
    ca_type: str = ""
    ticker_hints: list[str] = field(default_factory=list)

    def as_corpus_message(self) -> Message:
        return Message(
            issuer=self.issuer,
            published_at=self.published_at,
            source_url=self.source_url,
            text=self.text,
            index=self.index,
        )


def _plain(raw: str) -> str:
    text = _TAG.sub(" ", raw or "")
    return re.sub(r"\s+", " ", text).strip()


def _issuer_from_item(it: dict) -> str:
    data = it.get("data") if isinstance(it.get("data"), dict) else {}
    for key in ("issuer", "issuer_name", "org_name", "organization"):
        val = it.get(key) or (data.get(key) if isinstance(data, dict) else None)
        if isinstance(val, str) and val.strip():
            return val.strip()
        if isinstance(val, dict):
            name = val.get("name_ru") or val.get("name") or val.get("short_name")
            if name:
                return str(name).strip()
    for nest_key in ("organizations", "issuers", "orgs"):
        nest = data.get(nest_key) if isinstance(data, dict) else None
        if isinstance(nest, list) and nest:
            row = nest[0]
            if isinstance(row, dict):
                name = row.get("name_ru") or row.get("name") or row.get("short_name")
                if name:
                    return str(name).strip()
            elif isinstance(row, str) and row.strip():
                return row.strip()
    ca = str(it.get("ca_type") or "").strip()
    return ca or "НРД"


def _link_from_item(it: dict, index: int) -> str:
    data = it.get("data") if isinstance(it.get("data"), dict) else {}
    link = ""
    if isinstance(data, dict):
        link = str(data.get("link") or data.get("url") or "")
    if not link:
        link = str(it.get("link") or it.get("url") or "")
    if link:
        return link
    news_id = it.get("id") or it.get("content_id_out") or index
    return f"nsd://news/{news_id}"


def _ticker_hints(it: dict) -> list[str]:
    hints: list[str] = []
    data = it.get("data") if isinstance(it.get("data"), dict) else {}
    bags: list[Any] = []
    if isinstance(data, dict):
        for key in ("securities", "bonds", "instruments"):
            val = data.get(key)
            if isinstance(val, list):
                bags.extend(val)
            elif isinstance(val, dict):
                bags.append(val)
    for row in bags:
        if not isinstance(row, dict):
            continue
        for key in ("ticker", "secid", "isin", "reg_number", "name_ru", "name"):
            val = row.get(key)
            if val:
                hints.append(str(val).strip())
    return hints


def news_to_messages(items: list[dict]) -> list[NsdMessage]:
    out: list[NsdMessage] = []
    for i, it in enumerate(items):
        title = str(it.get("title_ru") or it.get("title") or "").strip()
        body = _plain(str(it.get("body_ru") or it.get("announce_ru") or it.get("body") or ""))
        text = (title + "\n" + body).strip()
        if not text:
            continue
        published = str(it.get("pub_date") or it.get("news_date") or "")[:10]
        nsd_id = str(it.get("id") or it.get("content_id_out") or len(out))
        out.append(
            NsdMessage(
                issuer=_issuer_from_item(it),
                published_at=published,
                source_url=_link_from_item(it, i),
                text=text,
                index=len(out),
                nsd_id=nsd_id,
                ca_type=str(it.get("ca_type") or ""),
                ticker_hints=_ticker_hints(it),
            )
        )
    return out


def nsd_fingerprint(message: NsdMessage) -> str:
    day = (message.published_at or "")[:10]
    return f"nsd|{message.nsd_id}|{day}|{(message.issuer or '')[:40]}"


def nsd_status(env: dict) -> dict:
    client = NsdClient(env)
    if not client.configured:
        return {
            "ok": False,
            "auth_configured": False,
            "note": (
                "Нужен NSD_API_KEY или NSD_JWT. "
                "Тест 14 дней: https://nsddata.ru/ru → «Стать клиентом» → тестовый доступ → GetNews. "
                "Ключ: https://nsddata.ru/ru/lk/api-key"
            ),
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
