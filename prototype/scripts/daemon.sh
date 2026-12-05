#!/usr/bin/env bash
# Autonomous agent daemon for VPS deployment.
# Runs: python run.py watch --interval 3600 (MCP portfolio + REST bond events + journal)
# Deploy: scp this file to VPS, then run as: nohup bash /opt/radar/daemon.sh &>/opt/radar/daemon.log &
set -uo pipefail

cd /opt/radar || { echo "RADAR DIR MISSING"; exit 1; }

# Load env
if [ -f .env ]; then
  set -a; source .env; set +a
fi

PYTHON="${PYTHON:-python3}"
INTERVAL="${WATCH_INTERVAL:-3600}"

echo "=== Radar daemon started $(date -u +%Y-%m-%dT%H:%M:%SZ) ==="
echo "interval=${INTERVAL}s | mode=MCP-primary"

while true; do
  echo "--- run $(date -u +%Y-%m-%dT%H:%M:%SZ) ---"
  $PYTHON run.py watch --interval $INTERVAL 2>&1 || echo "WATCH_ERROR exit=$?"
  echo "--- sleeping ${INTERVAL}s ---"
  sleep $INTERVAL
done
