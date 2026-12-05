#!/usr/bin/env bash
set -uo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
HOST=root@201.51.28.119
SSH=(-o BatchMode=yes -o ConnectTimeout=30 -o ServerAliveInterval=15)
REMOTE=/opt/radar

echo "== regen demo feed =="
.venv/bin/python run.py jury-demo --client keyword >/tmp/jd.log 2>&1
.venv/bin/python - <<'PY'
import json
d=json.load(open('ui/cards.json',encoding='utf-8'))
print('n=',len(d))
for c in d:
    hp=c.get('holder_position') or {}
    print('-',c.get('instrument_name'),'| src',hp.get('position_source'),'| demo',hp.get('demo'),'| in_port',hp.get('in_portfolio'))
PY

echo "== regen favorites mirror (MCP snapshot) =="
.venv/bin/python scripts/build_favorites_list.py || echo "WARN: build_favorites_list failed (using existing ui/favorites_list.json)"

echo "== deploy ui files (watch already stopped) =="
ssh "${SSH[@]}" "$HOST" "mkdir -p $REMOTE/ui/fonts $REMOTE/scripts"
scp "${SSH[@]}" ui/index.html        "$HOST:$REMOTE/ui/index.html"
scp "${SSH[@]}" ui/cards.json        "$HOST:$REMOTE/ui/cards.json"
scp "${SSH[@]}" ui/favorites_list.json  "$HOST:$REMOTE/ui/favorites_list.json"
scp "${SSH[@]}" ui/favorites_pulse.json "$HOST:$REMOTE/ui/favorites_pulse.json"
scp "${SSH[@]}" ui/build_meta.json   "$HOST:$REMOTE/ui/build_meta.json"
scp "${SSH[@]}" ui/sw.js             "$HOST:$REMOTE/ui/sw.js"
scp "${SSH[@]}" ui/fonts/manrope.css "$HOST:$REMOTE/ui/fonts/manrope.css"
scp "${SSH[@]}" ui/fonts/manrope-cyrillic-wght-normal.woff2    "$HOST:$REMOTE/ui/fonts/manrope-cyrillic-wght-normal.woff2"
scp "${SSH[@]}" ui/fonts/manrope-cyrillic-ext-wght-normal.woff2 "$HOST:$REMOTE/ui/fonts/manrope-cyrillic-ext-wght-normal.woff2"
scp "${SSH[@]}" ui/fonts/manrope-latin-wght-normal.woff2       "$HOST:$REMOTE/ui/fonts/manrope-latin-wght-normal.woff2"
scp "${SSH[@]}" ui/fonts/manrope-latin-ext-wght-normal.woff2   "$HOST:$REMOTE/ui/fonts/manrope-latin-ext-wght-normal.woff2"
scp "${SSH[@]}" data/demo_portfolio.json "$HOST:$REMOTE/data/demo_portfolio.json"
scp "${SSH[@]}" scripts/daemon.sh    "$HOST:$REMOTE/scripts/daemon.sh"
ssh "${SSH[@]}" "$HOST" "chmod +x $REMOTE/scripts/daemon.sh"

echo "== deploy python sources (new endpoints) =="
ssh "${SSH[@]}" "$HOST" "mkdir -p $REMOTE/src/radar"
scp "${SSH[@]}" src/radar/__main__.py     "$HOST:$REMOTE/src/radar/__main__.py"
scp "${SSH[@]}" src/radar/agent_mcp.py    "$HOST:$REMOTE/src/radar/agent_mcp.py"

echo "== rebuild & restart docker app (no db touch) =="
ssh "${SSH[@]}" "$HOST" "cd $REMOTE && set -a && source .env && set +a && cd deploy && docker compose -f docker-compose.prod.yml build app 2>&1 | tail -3 && docker compose -f docker-compose.prod.yml up -d --no-deps app 2>&1 && sleep 4 && docker compose -f docker-compose.prod.yml ps --format 'table {{.Name}}\t{{.Status}}' 2>&1"

echo "== verify public =="
sleep 2
curl -s -m 20 -o /tmp/pub.html -w 'index:%{http_code}\n' https://t-invest-radar.duckdns.org/
echo -n "demo-badge markup: "; grep -c "demo-pos-badge" /tmp/pub.html
echo -n "demo-data label: "; grep -c "ДЕМО-ДАННЫЕ" /tmp/pub.html
echo -n "MCP badge: "; grep -c "⛁ MCP" /tmp/pub.html
echo -n "rules-not-AI: "; grep -c "правила, не ИИ" /tmp/pub.html
echo -n "distinguish phrase: "; grep -c "что это значит для твоих облигаций" /tmp/pub.html
echo -n "limits block: "; grep -c "Что пока не подключено" /tmp/pub.html
echo -n "agent-pulse: "; grep -c "agent-pulse" /tmp/pub.html
echo -n "hiw open: "; grep -c 'id="how-it-works" open' /tmp/pub.html
echo -n "selfhost font css: "; grep -c "fonts/manrope.css" /tmp/pub.html
echo -n "no google fonts: "; grep -c "fonts.googleapis.com" /tmp/pub.html
curl -s -m 20 -o /dev/null -w 'font-css:%{http_code}\n' https://t-invest-radar.duckdns.org/fonts/manrope.css
curl -s -m 20 -o /dev/null -w 'font-cyr:%{http_code}\n' https://t-invest-radar.duckdns.org/fonts/manrope-cyrillic-wght-normal.woff2
curl -s -m 20 -o /dev/null -w 'sw.js:%{http_code}\n' https://t-invest-radar.duckdns.org/sw.js
curl -s -m 20 -o /dev/null -w 'journal:%{http_code}\n' 'https://t-invest-radar.duckdns.org/api/journal'
curl -s -m 20 -o /dev/null -w 'mcp-status:%{http_code}\n' 'https://t-invest-radar.duckdns.org/api/mcp-status'
echo -n "MCP-strip HTML: "; grep -c "mcp-status-strip" /tmp/pub.html
echo -n "MCP-primary: "; grep -c "основной протокол" /tmp/pub.html
curl -s -m 20 https://t-invest-radar.duckdns.org/cards.json | python3 -c "import sys,json;d=json.load(sys.stdin);hp=d[0].get('holder_position') or {};print('first:',d[0].get('instrument_name'),'src',hp.get('position_source'),'demo',hp.get('demo'))"
