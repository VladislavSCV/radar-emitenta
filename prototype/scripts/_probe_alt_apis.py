#!/usr/bin/env python3
import json
import ssl
import urllib.error
import urllib.request

ctx = ssl.create_default_context()


def get(url: str) -> None:
    print("GET", url)
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "radar-emitenta/0.1"})
        with urllib.request.urlopen(req, timeout=25, context=ctx) as resp:
            raw = resp.read()[:3000]
            print("status", resp.status, "len", len(raw))
            print(raw[:1200].decode("utf-8", errors="replace"))
    except Exception as exc:
        print("ERR", type(exc).__name__, exc)
    print("---")


def post(url: str, body: dict) -> None:
    print("POST", url)
    try:
        data = json.dumps(body).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=data,
            headers={"User-Agent": "radar-emitenta/0.1", "Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=25, context=ctx) as resp:
            raw = resp.read()[:2000]
            print("status", resp.status, "len", len(raw))
            print(raw[:1200].decode("utf-8", errors="replace"))
    except Exception as exc:
        print("ERR", type(exc).__name__, exc)
    print("---")


get("https://iss.moex.com/iss/sitenews.json?iss.meta=off")
get("https://iss.moex.com/iss/sitenews.json?iss.meta=off&start=0")
post(
    "https://ws2.cbonds.info/services/json/get_emissions/",
    {
        "auth": {"login": "test", "password": "test"},
        "quantity": {"limit": 2, "offset": 0},
        "fields": [{"field": "id"}, {"field": "isin_code"}, {"field": "emitent_name_rus"}],
    },
)
