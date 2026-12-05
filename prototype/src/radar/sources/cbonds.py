"""Cbonds JSON demo (login/password test). Не путать с NSD / ЦРКИ."""
from __future__ import annotations

import json
import urllib.error
import urllib.request
from dataclasses import dataclass
from typing import Any

from pathlib import Path

from ..corpus import Message
from ..httpjson import ApiError, ssl_context

ROOT = Path(__file__).resolve().parents[3]
BASE = "https://ws2.cbonds.info/services/json"


@dataclass
class CbondsHit:
    emission_id: str
    isin: str
    emitent: str
    raw: dict[str, Any]


@dataclass
class CbondsDefault:
    """Запись get_emission_default (дефолт / техдефолт / ковенант)."""

    default_id: str
    emission_id: str
    isin: str
    emitent: str
    status: str
    kind: str
    announcement_date: str
    default_date: str
    raw: dict[str, Any]


class CbondsClient:
    def __init__(self, env: dict | None = None, timeout: float = 30.0):
        env = env or {}
        self.timeout = timeout
        self.ctx = ssl_context(env, extra_ca_dir=ROOT / "certs")
        self.login = (env.get("CBONDS_LOGIN") or "test").strip() or "test"
        self.password = (env.get("CBONDS_PASSWORD") or "test").strip() or "test"

    def _post(self, operation: str, body: dict) -> dict:
        url = f"{BASE}/{operation.strip('/')}/"
        payload = dict(body)
        payload.setdefault("auth", {"login": self.login, "password": self.password})
        req = urllib.request.Request(
            url,
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "User-Agent": "radar-emitenta/0.1",
                "Content-Type": "application/json",
                "Accept": "application/json",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body_txt = e.read().decode("utf-8", errors="replace")[:500]
            raise ApiError(f"Cbonds HTTP {e.code}", status=e.code, body=body_txt) from e
        except urllib.error.URLError as e:
            raise ApiError(f"Cbonds сеть: {e.reason}") from e

    def emissions(self, *, limit: int = 10, offset: int = 0) -> list[CbondsHit]:
        data = self._post(
            "get_emissions",
            {
                "quantity": {"limit": limit, "offset": offset},
                "fields": [
                    {"field": "id"},
                    {"field": "isin_code"},
                    {"field": "emitent_name_rus"},
                    {"field": "emitent_name_eng"},
                    {"field": "document_rus"},
                ],
            },
        )
        items = data.get("items") if isinstance(data, dict) else []
        out: list[CbondsHit] = []
        for row in items or []:
            if not isinstance(row, dict):
                continue
            out.append(
                CbondsHit(
                    emission_id=str(row.get("id") or ""),
                    isin=str(row.get("isin_code") or ""),
                    emitent=str(row.get("emitent_name_rus") or row.get("emitent_name_eng") or ""),
                    raw=row,
                )
            )
        return out

    def emission_defaults(self, *, limit: int = 20, offset: int = 0) -> list[CbondsDefault]:
        data = self._post(
            "get_emission_default",
            {
                "quantity": {"limit": limit, "offset": offset},
                "sorting": [{"field": "announcement_date", "order": "desc"}],
                "fields": [
                    {"field": "id"},
                    {"field": "emission_id"},
                    {"field": "emission_isin_code"},
                    {"field": "announcement_date"},
                    {"field": "default_date"},
                    {"field": "estimated_date"},
                    {"field": "actual_date"},
                    {"field": "status_id"},
                    {"field": "type_id"},
                    {"field": "status_name_rus"},
                    {"field": "type_name_rus"},
                    {"field": "is_bond_first_default"},
                    {"field": "is_issuer_first_default"},
                ],
            },
        )
        items = data.get("items") if isinstance(data, dict) else []
        out: list[CbondsDefault] = []
        for row in items or []:
            if not isinstance(row, dict):
                continue
            out.append(
                CbondsDefault(
                    default_id=str(row.get("id") or ""),
                    emission_id=str(row.get("emission_id") or ""),
                    isin=str(row.get("emission_isin_code") or ""),
                    emitent="",
                    status=str(row.get("status_name_rus") or ""),
                    kind=str(row.get("type_name_rus") or ""),
                    announcement_date=_day(row.get("announcement_date")),
                    default_date=_day(row.get("default_date") or row.get("actual_date")),
                    raw=row,
                )
            )
        return out


def _day(raw: Any) -> str:
    text = str(raw or "").strip()
    return text[:10] if len(text) >= 10 else ""


def hits_to_messages(hits: list[CbondsHit]) -> list[Message]:
    """Черновик Message для пайплайна. Demo-набор Cbonds ограничен."""
    out: list[Message] = []
    for i, hit in enumerate(hits):
        if not hit.isin and not hit.emitent:
            continue
        text = (
            "Источник: Cbonds API (демо test/test), не центр раскрытия e-disclosure.\n"
            f"Эмитент: {hit.emitent or '—'}\n"
            f"ISIN: {hit.isin or '—'}\n"
            f"ID эмиссии: {hit.emission_id or '—'}\n"
            "Это справочная запись по выпуску из демо-базы Cbonds."
        )
        out.append(
            Message(
                issuer=hit.emitent or hit.isin or "Cbonds",
                published_at="",
                source_url=f"cbonds://emission/{hit.emission_id or i}",
                text=text,
                index=len(out),
            )
        )
    return out


def default_to_source_text(row: CbondsDefault) -> str:
    """Текст с честной подписью источника — quote берём отсюда."""
    status = row.status or "событие по выпуску"
    kind = row.kind or "обязательство"
    lines = [
        "Источник: Cbonds API (демо), не ЦРКИ и не e-disclosure.",
        f"Статус: {status}.",
        f"Тип обязательства: {kind}.",
        f"ISIN: {row.isin or '—'}.",
        f"Дата объявления: {row.announcement_date or '—'}.",
        f"Дата дефолта / факта: {row.default_date or '—'}.",
        "Запись из get_emission_default демо-базы Cbonds.",
    ]
    return "\n".join(lines)


def cbonds_fingerprint(row: CbondsDefault) -> str:
    day = row.default_date or row.announcement_date or ""
    return f"cbonds|{row.default_id}|{day}|{row.isin}"


def cbonds_status(env: dict | None = None) -> dict:
    client = CbondsClient(env)
    try:
        hits = client.emissions(limit=2)
        defaults = client.emission_defaults(limit=2)
        return {
            "ok": True,
            "auth": "demo_or_env",
            "emissions_n": len(hits),
            "defaults_n": len(defaults),
            "sample_defaults": [
                {
                    "id": d.default_id,
                    "isin": d.isin,
                    "status": d.status,
                    "default_date": d.default_date,
                }
                for d in defaults[:2]
            ],
            "note": "Публичный demo login/password test. Полная база — коммерция Cbonds.",
        }
    except ApiError as e:
        return {"ok": False, "error": str(e), "status": e.status, "body": e.body[:300]}
