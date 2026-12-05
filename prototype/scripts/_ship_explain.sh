#!/usr/bin/env bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
HOST=root@201.51.28.119

# На сервере каталог может быть /opt/radar или опечатка /opt/rada
REMOTE=$(ssh -o BatchMode=yes "$HOST" 'if [ -d /opt/radar/src ]; then echo /opt/radar; elif [ -d /opt/rada/src ]; then echo /opt/rada; else ls -d /opt/rada* /opt/radar* 2>/dev/null; fi')
echo "REMOTE=$REMOTE"
test -n "$REMOTE"

scp -o BatchMode=yes \
  src/radar/shares.py \
  src/radar/tinvest.py \
  src/radar/card.py \
  src/radar/pulse.py \
  "$HOST:$REMOTE/src/radar/"

scp -o BatchMode=yes ui/index.html "$HOST:$REMOTE/ui/index.html"
scp -o BatchMode=yes scripts/_probe_cnru_explain.py "$HOST:$REMOTE/scripts/_probe_cnru_explain.py"

ssh -o BatchMode=yes "$HOST" "REMOTE='$REMOTE' bash -s" <<'EOF'
set -euo pipefail
cd "$REMOTE"
echo "IN=$(pwd)"
ls src/radar/shares.py ui/index.html
# пересобрать образ watch/app тяжело — правим volume ui сразу, код подхватит watch при рестарте
if docker compose -f deploy/docker-compose.prod.yml ps >/dev/null 2>&1; then
  COMPOSE="docker compose -f deploy/docker-compose.prod.yml"
elif [ -f deploy/docker-compose.prod.yml ]; then
  COMPOSE="docker compose -f deploy/docker-compose.prod.yml"
else
  COMPOSE=""
fi

# прогон карточки CNRU на хосте с доступом к API
if [ -x .venv/bin/python ]; then
  PY=.venv/bin/python
elif command -v python3 >/dev/null; then
  PY=python3
else
  PY=""
fi

if [ -n "$PY" ]; then
  PYTHONPATH=src "$PY" scripts/_probe_cnru_explain.py || echo PROBE_FAIL
else
  echo NO_LOCAL_PY
fi

# если ui смонтирован в контейнер — cards уже на диске; перезапустим watch чтобы подтянул код
if [ -n "$COMPOSE" ]; then
  $COMPOSE up -d --build watch app || $COMPOSE up -d watch app || true
fi

python3 - <<'PY' || true
import json
from pathlib import Path
p=Path("ui/cards.json")
c=json.loads(p.read_text(encoding="utf-8"))
for x in c:
    if (x.get("ticker") or "").upper()=="CNRU":
        ex=x.get("explain") or {}
        print("CNRU_CAUSE", ex.get("cause_kind"))
        print("CNRU_CAUSE_TXT", (ex.get("cause") or "")[:180])
        print("CNRU_CTX", ex.get("context"))
        break
else:
    print("CNRU_MISSING")
PY
EOF

echo "=== verify public ==="
sleep 2
curl -sS -m 20 -o /tmp/cards_after.json https://t-invest-radar.duckdns.org/cards.json
python3 - <<'PY'
import json
c=json.loads(open("/tmp/cards_after.json",encoding="utf-8").read())
for x in c:
    if (x.get("ticker") or "").upper()=="CNRU":
        ex=x.get("explain") or {}
        print("PUBLIC_CNRU", ex.get("cause_kind"), bool(ex.get("what")), bool(ex.get("cause")))
        print((ex.get("cause") or "")[:200])
        break
else:
    print("PUBLIC_NO_CNRU")
print("tickers", [x.get("ticker") for x in c])
PY
curl -sS -m 20 https://t-invest-radar.duckdns.org/index.html | grep -c 'explain-cause-block' || true
