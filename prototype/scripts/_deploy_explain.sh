#!/usr/bin/env bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype

echo "=== live cards before ==="
curl -sS -m 20 -o /tmp/cards_live.json https://t-invest-radar.duckdns.org/cards.json || true
python3 - <<'PY'
import json
from pathlib import Path
p=Path("/tmp/cards_live.json")
if not p.exists() or p.stat().st_size<10:
    print("no live cards")
else:
    c=json.loads(p.read_text(encoding="utf-8"))
    print("n", len(c))
    for x in c:
        print(x.get("ticker"), x.get("level"), (x.get("headline") or "")[:60], "explain", bool(x.get("explain")))
PY

echo "=== who is 201.51.28.119 ==="
getent hosts t-invest-radar.duckdns.org || true
ssh -o BatchMode=yes -o ConnectTimeout=12 root@201.51.28.119 'echo HOST=$(hostname); ls -la /opt 2>&1 | head; ls -la /opt/radar 2>&1 | head; docker ps 2>&1 | head' || true

echo "=== build local CNRU card from known verified candle+dividend numbers (unit path) ==="
PYTHONPATH=src .venv/bin/python - <<'PY'
import json
from dataclasses import asdict
from pathlib import Path
from radar.shares import build_share_card
from radar.tinvest import ShareDividend

# Цифры как в живом уведомлении пользователя + дивиденд из календаря T-Invest
# (даты/сумма совпадают с тем, что подтвердила Алиса по API-календарю; локальный REST недоступен)
div = ShareDividend(
    amount=33.0,
    currency="rub",
    payment_date="2026-12-14T00:00:00Z",
    declared_date="2026-11-20T00:00:00Z",
    last_buy_date="2026-11-27T00:00:00Z",
    record_date="2026-11-30T00:00:00Z",
    dividend_type="Regular Cash",
    close_price=None,
    yield_value=None,
)
card = build_share_card(
    name="Циан",
    ticker="CNRU",
    instrument_id="b125d6c0-e90b-49be-8b75-f7e1990250a0",
    day="2026-11-30",
    prev_day="2026-11-27",
    prev=806.80,
    last=778.80,
    pct=-3.47,
    dividends=[div],
)
assert card is not None
assert card.explain["cause_kind"] == "dividend_gap"
path = Path("ui/cards.json")
existing = []
if path.is_file():
    existing = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(existing, list):
        existing = []
kept = [r for r in existing if (r.get("ticker") or "").upper() != "CNRU"]
kept.insert(0, asdict(card))
path.write_text(json.dumps(kept, ensure_ascii=False, indent=2), encoding="utf-8")
print("LOCAL_CARD", card.explain["cause_kind"])
print("CAUSE", card.explain["cause"][:200])
print("WROTE", path)
PY
