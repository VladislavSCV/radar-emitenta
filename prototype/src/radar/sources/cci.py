"""ЦКИ Мосбиржи (ISS /iss/cci/...). Без подписки справочники открыты, отчёты пустые."""
from __future__ import annotations

import json
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from pathlib import Path

from ..httpjson import ApiError, ssl_context

ROOT = Path(__file__).resolve().parents[3]
BASE = "https://iss.moex.com/iss"


class CciClient:
    def __init__(self, env: dict, timeout: float = 30.0):
        self.env = env
        self.timeout = timeout
        self.ctx = ssl_context(env, extra_ca_dir=ROOT / "certs")
        # опционально: логин/пароль Moex Passport или токен тестового доступа
        self.user = (env.get("CCI_USER") or env.get("MOEX_ISS_USER") or "").strip()
        self.password = (env.get("CCI_PASSWORD") or env.get("MOEX_ISS_PASSWORD") or "").strip()

    def _get(self, path: str, params: dict | None = None) -> dict:
        q = urllib.parse.urlencode(params or {})
        url = f"{BASE}{path}.json" + (f"?{q}" if q else "")
        headers = {"User-Agent": "radar-emitenta/0.1", "Accept": "application/json"}
        req = urllib.request.Request(url, headers=headers)
        # basic auth if provided (Moex Passport для подписчиков ЦКИ)
        if self.user and self.password:
            import base64
            token = base64.b64encode(f"{self.user}:{self.password}".encode()).decode()
            req.add_header("Authorization", "Basic " + token)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.ctx) as resp:
                return json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="replace")[:500]
            raise ApiError(f"CCI HTTP {e.code}", status=e.code, body=body) from e
        except urllib.error.URLError as e:
            raise ApiError(f"CCI сеть: {e.reason}") from e

    @staticmethod
    def _table(payload: dict, name: str) -> list[dict[str, Any]]:
        block = payload.get(name) or {}
        cols = block.get("columns") or []
        rows = block.get("data") or []
        return [dict(zip(cols, row)) for row in rows]

    def periods(self, limit: int = 20) -> list[dict]:
        return self._table(self._get("/cci/reference/periods", {"limit": limit}), "periods")

    def companies(self, limit: int = 50) -> list[dict]:
        return self._table(self._get("/cci/info/companies", {"limit": limit}), "cci_companies")

    def reports(self, limit: int = 50, company_id: int | None = None) -> list[dict]:
        if company_id is not None:
            path = f"/cci/reporting/corp-info/companies/{company_id}/reports"
        else:
            path = "/cci/reporting/corp-info/reports"
        return self._table(self._get(path, {"limit": limit}), "cci_corp_info")


def cci_status(env: dict) -> dict:
    client = CciClient(env)
    try:
        periods = client.periods(5)
        companies = client.companies(5)
        reports = client.reports(5)
        return {
            "ok": True,
            "auth_configured": bool(client.user and client.password),
            "periods": len(periods),
            "companies": len(companies),
            "reports": len(reports),
            "note": (
                "Без подписки ЦКИ обычно periods > 0, а companies/reports = 0. "
                "Полные раскрытия — после тестового доступа (datasales@nsd.ru / кабинет ЦКИ)."
                if len(reports) == 0
                else "Есть строки отчётов — можно тянуть в корпус."
            ),
        }
    except ApiError as e:
        return {"ok": False, "error": str(e), "status": e.status, "body": e.body[:300]}
