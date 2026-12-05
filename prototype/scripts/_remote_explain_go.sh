#!/usr/bin/env bash
set -euo pipefail
echo "== tree =="
ls -la /opt/radar
ls -la /opt/radar/ui 2>/dev/null | head || echo 'no ui'
ls -la /opt/rada 2>/dev/null | head || echo 'no rada'
echo "== docker names =="
docker ps -a | awk 'NR==1 || tolower($0) ~ /radar|invest/'
echo "== compose =="
find /opt/radar /opt/rada -name 'docker-compose*.yml' 2>/dev/null
find /opt/radar /opt/rada -name 'cards.json' 2>/dev/null
