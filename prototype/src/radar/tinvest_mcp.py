"""Клиент MCP Т-Инвестиций (Streamable HTTP, песочница). Имена tools берём с сервера."""
from __future__ import annotations

from typing import Any

from pathlib import Path

from .httpjson import ApiError, parse_json_or_sse, post_json, ssl_context

ROOT = Path(__file__).resolve().parents[2]

SANDBOX_MCP = "https://sandbox-invest-public-api.tbank.ru/mcp"
PROTOCOL = "2025-03-26"


class TInvestMCP:
    def __init__(self, env: dict, timeout: float = 45.0):
        self.token = (env.get("T_INVEST_SANDBOX_TOKEN") or env.get("INVEST_SANDBOX_TOKEN") or "").strip()
        self.url = (env.get("T_INVEST_MCP_URL") or SANDBOX_MCP).rstrip("/")
        self.timeout = timeout
        self.ctx = ssl_context(env, extra_ca_dir=ROOT / "certs")
        self.session_id = ""
        self._id = 0
        self.protocol = PROTOCOL

    def require_token(self) -> None:
        if not self.token:
            raise ApiError("нет T_INVEST_SANDBOX_TOKEN в .env")

    def _headers(self) -> dict[str, str]:
        h = {
            "Content-Type": "application/json",
            "Accept": "application/json, text/event-stream",
            "Authorization": "Bearer " + self.token,
            "MCP-Protocol-Version": self.protocol,
        }
        if self.session_id:
            h["Mcp-Session-Id"] = self.session_id
        return h

    def _rpc(self, method: str, params: dict | None = None, notify: bool = False) -> dict | None:
        self.require_token()
        self._id += 1
        payload: dict[str, Any] = {"jsonrpc": "2.0", "method": method}
        if not notify:
            payload["id"] = self._id
        if params is not None:
            payload["params"] = params
        status, hdrs, raw = post_json(self.url, payload, self._headers(), self.timeout, self.ctx)
        sid = hdrs.get("mcp-session-id")
        if sid:
            self.session_id = sid
        if notify:
            return {"http": status}
        parsed = parse_json_or_sse(hdrs.get("content-type", ""), raw)
        if not isinstance(parsed, dict):
            raise ApiError("MCP: не JSON")
        if parsed.get("error"):
            err = parsed["error"]
            raise ApiError(f"MCP {err.get('code')}: {err.get('message')}")
        return parsed.get("result") if "result" in parsed else parsed

    def initialize(self) -> dict:
        result = self._rpc("initialize", {
            "protocolVersion": PROTOCOL,
            "capabilities": {},
            "clientInfo": {"name": "radar-emitenta", "version": "0.1.0"},
        }) or {}
        chosen = result.get("protocolVersion")
        if chosen:
            self.protocol = chosen
        try:
            self._rpc("notifications/initialized", {}, notify=True)
        except ApiError:
            pass
        return result

    def list_tools(self) -> list[dict]:
        if self._id == 0:
            self.initialize()
        tools: list[dict] = []
        cursor = None
        for _ in range(20):
            params: dict[str, Any] = {}
            if cursor:
                params["cursor"] = cursor
            result = self._rpc("tools/list", params) or {}
            tools.extend(result.get("tools") or [])
            cursor = result.get("nextCursor")
            if not cursor:
                break
        return tools

    def call_tool(self, name: str, arguments: dict | None = None) -> Any:
        if not self._id:
            self.initialize()
        return self._rpc("tools/call", {"name": name, "arguments": arguments or {}})


def list_tool_names(env: dict) -> dict:
    mcp = TInvestMCP(env)
    init = mcp.initialize()
    tools = mcp.list_tools()
    return {
        "endpoint": mcp.url,
        "protocol": mcp.protocol,
        "server": init.get("serverInfo"),
        "n_tools": len(tools),
        "tools": [
            {"name": t.get("name"), "description": (t.get("description") or "")[:240]}
            for t in tools
        ],
    }
