#!/usr/bin/env bash
set -euo pipefail
REMOTE=/opt/radar
cd "$REMOTE"

echo "== who listens 8780 =="
ss -ltnp | awk 'NR==1 || /:8780/' || netstat -ltnp 2>/dev/null | awk 'NR==1 || /:8780/' || true
docker ps -a | head -40

echo "== sync code from /tmp/explain_payload =="
cp /tmp/explain_payload/shares.py "$REMOTE/src/radar/shares.py"
cp /tmp/explain_payload/tinvest.py "$REMOTE/src/radar/tinvest.py"
cp /tmp/explain_payload/card.py "$REMOTE/src/radar/card.py"
cp /tmp/explain_payload/pulse.py "$REMOTE/src/radar/pulse.py"
cp /tmp/explain_payload/index.html "$REMOTE/ui/index.html"
cp /tmp/explain_payload/_probe_cnru_explain.py "$REMOTE/scripts/_probe_cnru_explain.py"
cp /tmp/explain_payload/test_shares.py "$REMOTE/tests/test_shares.py"

# Prefer docker compose app/watch if up; else host python with local .venv if any
APP=""
if docker compose -f deploy/docker-compose.prod.yml --env-file deploy/db.env ps -q app 2>/dev/null | grep -q .; then
  APP=compose
elif docker ps --format '{{.Names}}' | grep -q 'deploy-app\|radar-app\|radar_app'; then
  APP=docker
fi

echo "== run probe =="
if [ -x .venv/bin/python ]; then
  PYTHONPATH=src .venv/bin/python scripts/_probe_cnru_explain.py
elif command -v python3 >/dev/null; then
  # install minimal deps? quote verify is pure; need only stdlib + project
  PYTHONPATH=src python3 scripts/_probe_cnru_explain.py
else
  echo NO_PYTHON
  exit 1
fi

echo "== summary =="
python3 - <<'PY'
import json
from pathlib import Path
cards=json.loads(Path('ui/cards.json').read_text(encoding='utf-8'))
c=next((x for x in cards if (x.get('ticker') or '').upper()=='CNRU'), None)
print('HAS_CNRU', bool(c))
if not c:
    raise SystemExit(0)
ex=c.get('explain') or {}
print('HEAD', c.get('headline'))
print('CAUSE_KIND', ex.get('cause_kind'))
print('CAUSE', (ex.get('cause') or '')[:260])
print('DATES', ex.get('dates'))
print('CONTEXT', ex.get('context'))
print('LINKS', [L.get('url') for L in (ex.get('links') or [])])
print('HAS_EXPLAIN_WHAT', bool(ex.get('what')))
# ensure index has explain blocks
html=Path('ui/index.html').read_text(encoding='utf-8')
print('UI_EXPLAIN_CAUSE', 'explain-cause-block' in html)
print('UI_EXPLAIN_CONTEXT', 'explain-context-block' in html)
PY

# If app serves from container image UI mount, restart so code changes apply later;
# UI volume is already file-copied.
if [ -f deploy/db.env ] && [ -f deploy/docker-compose.prod.yml ]; then
  docker compose -f deploy/docker-compose.prod.yml --env-file deploy/db.env ps || true
fi

# Also copy to typo path if nginx somehow uses it
if [ -d /opt/rada/ui ]; then
  cp "$REMOTE/ui/index.html" /opt/rada/ui/index.html
  cp "$REMOTE/ui/cards.json" /opt/rada/ui/cards.json
fi

curl -skS -m 10 'https://t-invest-radar.duckdns.org/cards.json' | python3 - <<'PY'
import sys,json
cards=json.load(sys.stdin)
c=next((x for x in cards if (x.get('ticker') or '').upper()=='CNRU'), None)
print('PUBLIC_HAS_CNRU', bool(c))
print('PUBLIC_HAS_EXPLAIN', bool((c or {}).get('explain')))
print('PUBLIC_CAUSE_KIND', ((c or {}).get('explain') or {}).get('cause_kind'))
PY
