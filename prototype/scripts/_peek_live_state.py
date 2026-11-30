#!/usr/bin/env python3
"""Снимок локальных cards + живой сайт. Без секретов."""
from __future__ import annotations

import json
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def load_local() -> list[dict]:
    path = ROOT / "ui" / "cards.json"
    if not path.is_file():
        return []
    data = json.loads(path.read_text(encoding="utf-8"))
    return data if isinstance(data, list) else []


def fetch(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "radar-check/1.0"})
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", errors="replace")


def summarize(cards: list[dict], label: str) -> None:
    print(f"== {label}: {len(cards)} ==")
    for card in cards[:20]:
        print(
            card.get("ticker"),
            card.get("level"),
            card.get("event_type"),
            (card.get("source_date") or "")[:16],
            "|",
            (card.get("headline") or "")[:70],
        )


def main() -> None:
    local = load_local()
    summarize(local, "local")
    meta = ROOT / "ui" / "build_meta.json"
    if meta.is_file():
        print("-- meta --")
        print(meta.read_text(encoding="utf-8")[:900])

    for url in (
        "https://t-invest-radar.duckdns.org/cards.json",
        "https://t-invest-radar.duckdns.org/index.html?open=AFLT",
    ):
        print(f"-- fetch {url} --")
        try:
            body = fetch(url)
        except Exception as exc:
            print("ERR", type(exc).__name__, str(exc)[:160])
            continue
        if url.endswith("cards.json"):
            remote = json.loads(body)
            summarize(remote if isinstance(remote, list) else [], "remote")
        else:
            lower = body.lower()
            print("len", len(body))
            print("has_chess", "chess girls" in lower or "шахмат" in lower)
            print("has_radar", "радар" in lower)
            print("has_aeroflot", "аэрофлот" in lower or "aflt" in lower)
            print("has_monopoly", "монопол" in lower)


if __name__ == "__main__":
    main()
