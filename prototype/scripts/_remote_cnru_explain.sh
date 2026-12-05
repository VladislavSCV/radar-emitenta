#!/usr/bin/env bash
set -euo pipefail
# Копирует код пояснений на сервер, собирает CNRU, обновляет UI.
HOST=root@201.51.28.119
ROOT=/home/vs/SCIENCE/Business/tb/prototype
REMOTE=/opt/radar

cd "$ROOT"
scp -o BatchMode=yes \
  src/radar/shares.py \
  src/radar/tinvest.py \
  src/radar/card.py \
  src/radar/pulse.py \
  ui/index.html \
  scripts/_probe_cnru_explain.py \
  "$HOST:$REMOTE/tmp_explain/" 2>/dev/null || true

ssh -o BatchMode=yes "$HOST" bash -s <<'EOF'
set -euo pipefail
cd /opt/radar
mkdir -p tmp_explain
# файлы могли приехать в tmp_explain — разложим
if [[ -f tmp_explain/shares.py ]]; then
  cp tmp_explain/shares.py src/radar/shares.py
  cp tmp_explain/tinvest.py src/radar/tinvest.py
  cp tmp_explain/card.py src/radar/card.py
  cp tmp_explain/pulse.py src/radar/pulse.py
  cp tmp_explain/index.html ui/index.html
  cp tmp_explain/_probe_cnru_explain.py scripts/_probe_cnru_explain.py
fi
# если scp клал прямо в пути выше — ок
export PYTHONPATH=src
python3 scripts/_probe_cnru_explain.py || .venv/bin/python scripts/_probe_cnru_explain.py || docker compose -f deploy/docker-compose.prod.yml exec -T watch python scripts/_probe_cnru_explain.py
# перезапуск app не обязателен: ui смонтирован volume
echo REMOTE_OK
EOF
