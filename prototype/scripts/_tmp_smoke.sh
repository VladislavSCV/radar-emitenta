#!/usr/bin/env bash
set -uo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
.venv/bin/python run.py jury-demo --client keyword 2>&1 | grep -E '"cards"|verified|red_cards|with_position'
(.venv/bin/python run.py serve --port 8799 >/tmp/radar_serve.log 2>&1 &)
sleep 3
echo "--- HTTP index ---"
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8799/
echo "--- MCP ---"
curl -s 'http://127.0.0.1:8799/api/mcp?issuer=%D0%9C%D0%93%D0%9A%D0%9B' | head -c 400
echo
echo "--- cards count ---"
.venv/bin/python -c "import json;print(len(json.load(open('ui/cards.json',encoding='utf-8'))))"
echo "--- has verified badge in html? ---"
grep -c "ПРОВЕРЕНО КОДОМ" ui/index.html
echo "--- privacy split? ---"
grep -c "privacy-split" ui/index.html
