#!/usr/bin/env bash
# Деплой Радара эмитента на 201.51.28.119. ТОЛЬКО проект deploy (deploy-*).
# Чужие стеки (ryadom, contentops, fib*) не затрагиваются.
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype

HOST=root@201.51.28.119
SSH=(-o BatchMode=yes -o ConnectTimeout=30 -o ServerAliveInterval=15)
STAMP=$(date +%Y%m%d_%H%M%S)
REMOTE=/opt/radar
COMPOSE="docker compose -p deploy -f deploy/docker-compose.prod.yml --env-file deploy/db.env"

echo "== 0. Проверяю сервер и наш проект =="
ssh "${SSH[@]}" "$HOST" "hostname; docker ps --format '{{.Names}}' | grep -E '^deploy-(app|watch|db)-1$'"

echo "== 1. Бэкап =="
ssh "${SSH[@]}" "$HOST" "mkdir -p $REMOTE/backup_$STAMP && cp -a $REMOTE/ui $REMOTE/backup_$STAMP/ui && cp -a $REMOTE/src $REMOTE/backup_$STAMP/src && echo backup:$REMOTE/backup_$STAMP"

echo "== 2. Сначала ОСТАНАВЛИВАЮ watch, чтобы не затирал курируемую ленту =="
ssh "${SSH[@]}" "$HOST" "docker stop deploy-watch-1 >/dev/null 2>&1 && echo watch:stopped || echo watch:already-stopped"

echo "== 3. Копирую файлы =="
scp "${SSH[@]}" ui/index.html                          "$HOST:$REMOTE/ui/index.html"
scp "${SSH[@]}" ui/cards.json                          "$HOST:$REMOTE/ui/cards.json"
scp "${SSH[@]}" ui/build_meta.json                     "$HOST:$REMOTE/ui/build_meta.json"
scp "${SSH[@]}" src/radar/agent.py                     "$HOST:$REMOTE/src/radar/agent.py"
scp "${SSH[@]}" src/radar/__main__.py                  "$HOST:$REMOTE/src/radar/__main__.py"
scp "${SSH[@]}" src/radar/issuer_mcp.py                "$HOST:$REMOTE/src/radar/issuer_mcp.py"
scp "${SSH[@]}" src/radar/pulse.py                     "$HOST:$REMOTE/src/radar/pulse.py"
scp "${SSH[@]}" data/demo_portfolio.json               "$HOST:$REMOTE/data/demo_portfolio.json"
scp "${SSH[@]}" data/demo_corpus.txt                   "$HOST:$REMOTE/data/demo_corpus.txt"
scp "${SSH[@]}" scripts/demo_mcp.py                    "$HOST:$REMOTE/scripts/demo_mcp.py"
scp "${SSH[@]}" scripts/measure_latency.py             "$HOST:$REMOTE/scripts/measure_latency.py"

echo "== 4. Пересобираю и перезапускаю ТОЛЬКО app (правильный пароль БД) =="
ssh "${SSH[@]}" "$HOST" "cd $REMOTE && ($COMPOSE build app && $COMPOSE up -d --no-deps app) 2>&1 | tail -8"

echo "== 5. Проверка живого сайта =="
sleep 4
ssh "${SSH[@]}" "$HOST" 'bash -s' <<'EOF'
echo -n "index: "; curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8780/
echo -n "badge: "; curl -s http://127.0.0.1:8780/ | grep -c 'ПРОВЕРЕНО КОДОМ'
curl -s http://127.0.0.1:8780/cards.json | python3 -c "import sys,json;d=json.load(sys.stdin);print('cards:',len(d));hp=d[0].get('holder_position') or {};print('first:',d[0].get('instrument_name'),'qty',hp.get('qty'),'share',hp.get('portfolio_share_pct'))"
EOF

echo "DEPLOY_DONE $STAMP"
