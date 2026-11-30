"""Пробник GetBondEvents по нескольким эмитентам."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.corpus import load_env  # noqa: E402
from radar.tinvest import SandboxClient  # noqa: E402

QUERIES = ["МГКЛ", "КЛВЗ", "Урожай", "СибСульфур", "Агро-Фрегат", "Ойл Ресурс"]


def main() -> int:
    env = load_env(ROOT / ".env")
    client = SandboxClient(env)
    client.require_token()
    out = []
    for q in QUERIES:
        try:
            hits = client.find_instruments(q)
        except Exception as e:
            out.append({"query": q, "error": str(e)})
            continue
        if not hits:
            out.append({"query": q, "hits": 0})
            continue
        hit = hits[0]
        iid = hit.uid or hit.figi
        cpn = client.get_bond_events(iid, "EVENT_TYPE_CPN")
        try:
            call = client.get_bond_events(iid, "EVENT_TYPE_CALL")
        except Exception:
            call = []
        alerts = [
            {
                "type": e.event_type,
                "execution": e.execution,
                "level": e.level,
                "pay_date": e.pay_date,
                "note": (e.note or "")[:180],
            }
            for e in (cpn + call)
            if e.level == "red" or "CALL" in (e.event_type or "").upper()
            or any(w in (e.note or "").lower() for w in ("просроч", "дефолт", "отказал", "задерж"))
        ]
        out.append({
            "query": q,
            "name": hit.name,
            "ticker": hit.ticker,
            "isin": hit.isin,
            "cpn": len(cpn),
            "call": len(call),
            "alerts": alerts[:5],
        })
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
