#!/bin/bash
set -euo pipefail
cd /opt/radar
echo ---COMPOSE---
grep -n interval deploy/docker-compose.prod.yml || true
echo ---FILES---
ls -la src/radar/cbonds_watch.py src/radar/sources/cbonds.py
docker exec deploy-watch-1 ls /app/src/radar/cbonds_watch.py
docker exec deploy-watch-1 python -c 'from radar.cbonds_watch import scan_cbonds_defaults; print("cbonds_import_ok")'
# ensure interval 60 in compose
python3 - <<'PY'
from pathlib import Path
p = Path("/opt/radar/deploy/docker-compose.prod.yml")
text = p.read_text(encoding="utf-8")
old = text
text = text.replace('--interval", "300"', '--interval", "60"')
text = text.replace("--interval\", \"300\"", "--interval\", \"60\"")
if '["python", "run.py", "watch", "--interval", "60"]' not in text and "watch:" in text:
    # force line if present as 300
    text = text.replace('"300"', '"60"') if "--interval" in text else text
p.write_text(text, encoding="utf-8")
print("compose_changed", old != text)
print(p.read_text(encoding="utf-8").split("watch:")[1][:300] if "watch:" in p.read_text(encoding="utf-8") else "no watch")
PY
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml up -d --force-recreate watch
sleep 4
echo ---ARGS---
docker inspect deploy-watch-1 --format='{{json .Config.Cmd}}'
echo
echo ---ONESHOT---
docker exec deploy-watch-1 python run.py watch --interval 0 2>&1 | tail -80
echo FIX_DONE
