#!/usr/bin/env bash
set -euo pipefail
curl -sS -m 25 -w "\nHTTP:%{http_code}\n" -o /tmp/cards_after.json https://t-invest-radar.duckdns.org/cards.json || true
python3 - <<'PY'
import json
from pathlib import Path
raw=Path("/tmp/cards_after.json").read_text(encoding="utf-8", errors="replace")
print("bytes", len(raw))
print("head", raw[:120].replace("\n"," "))
try:
    c=json.loads(raw)
except Exception as e:
    print("JSON_FAIL", e)
    raise SystemExit(1)
print("tickers", [x.get("ticker") for x in c])
for x in c:
    if (x.get("ticker") or "").upper()=="CNRU":
        ex=x.get("explain") or {}
        print("PUBLIC_CNRU_CAUSE", ex.get("cause_kind"))
        print("WHAT", (ex.get("what") or "")[:160])
        print("CAUSE", (ex.get("cause") or "")[:220])
        print("CTX", ex.get("context"))
        print("DATES", ex.get("dates"))
        print("LINKS", [L.get("url") for L in (ex.get("links") or [])])
        break
else:
    print("PUBLIC_NO_CNRU")
PY
curl -sS -m 20 https://t-invest-radar.duckdns.org/index.html | grep -c 'explain-cause-block' || true
ssh -o BatchMode=yes root@201.51.28.119 'python3 - <<"PY"
import json
c=json.load(open("/opt/radar/ui/cards.json",encoding="utf-8"))
print("SERVER", [(x.get("ticker"), bool(x.get("explain")), (x.get("explain") or {}).get("cause_kind")) for x in c])
PY'
