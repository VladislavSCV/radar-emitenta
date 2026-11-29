"""HTTPS JSON POST. Токен не логируется."""
from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.request
from pathlib import Path


class ApiError(RuntimeError):
    def __init__(self, message: str, status: int | None = None, body: str = ""):
        super().__init__(message)
        self.status = status
        self.body = body


def ssl_context(env: dict, extra_ca_dir: Path | None = None) -> ssl.SSLContext:
    if (env.get("T_INVEST_INSECURE_SSL") or "").strip() in {"1", "true", "yes"}:
        ctx = ssl._create_unverified_context()
        return ctx
    ctx = ssl.create_default_context()
    bundle = env.get("T_INVEST_CA_BUNDLE") or ""
    if bundle:
        ctx.load_verify_locations(cafile=bundle)
    if extra_ca_dir and extra_ca_dir.is_dir():
        for p in extra_ca_dir.iterdir():
            if p.suffix.lower() in {".cer", ".crt", ".pem"}:
                try:
                    ctx.load_verify_locations(cafile=str(p))
                except ssl.SSLError:
                    pass
    return ctx


def post_json(url: str, payload: dict | None, headers: dict[str, str],
              timeout: float, ctx: ssl.SSLContext) -> tuple[int, dict[str, str], bytes]:
    data = None if payload is None else json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout, context=ctx) as resp:
            raw = resp.read()
            hdrs = {k.lower(): v for k, v in resp.headers.items()}
            return resp.status, hdrs, raw
    except urllib.error.HTTPError as e:
        body = e.read() if e.fp else b""
        text = body.decode("utf-8", errors="replace")[:2000]
        raise ApiError(f"HTTP {e.code}", status=e.code, body=text) from e
    except urllib.error.URLError as e:
        raise ApiError(f"сеть: {e.reason}") from e


def parse_json_or_sse(content_type: str, raw: bytes) -> dict | None:
    text = raw.decode("utf-8", errors="replace").strip()
    if not text:
        return None
    ct = (content_type or "").lower()
    if "text/event-stream" in ct or text.startswith("event:") or text.startswith("data:"):
        for line in text.splitlines():
            if line.startswith("data:"):
                chunk = line[5:].strip()
                if chunk and chunk != "[DONE]":
                    return json.loads(chunk)
        return None
    return json.loads(text)
