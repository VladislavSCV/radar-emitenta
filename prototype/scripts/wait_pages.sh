#!/bin/bash
set -euo pipefail
URL="https://vladislavscv.github.io/radar-emitenta-demo/"
for i in $(seq 1 12); do
  st=$(gh api repos/VladislavSCV/radar-emitenta-demo/pages --jq .status || echo unknown)
  code=$(curl -s -o /dev/null -w "%{http_code}" "$URL" || echo 000)
  echo "try=$i pages_status=$st http=$code"
  if [ "$code" = "200" ]; then
    curl -s -o /dev/null -w "cards=%{http_code}\n" "${URL}cards.json"
    exit 0
  fi
  sleep 8
done
exit 1
