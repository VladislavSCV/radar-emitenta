#!/bin/bash
set -euo pipefail
cp /tmp/docker-compose.prod.yml /opt/radar/deploy/docker-compose.prod.yml
bash /tmp/_remote_watch_diag.sh || true
cd /opt/radar
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml up -d --force-recreate watch
sleep 95
echo ---ARGS---
docker inspect deploy-watch-1 --format='{{json .Config.Cmd}}'
echo
echo ---LOGS---
docker logs --tail 50 deploy-watch-1 2>&1 || true
echo ---META---
python3 - <<'PY'
import json
from pathlib import Path
p=Path('/opt/radar/ui/build_meta.json')
if not p.exists():
    print('no build_meta yet')
else:
    d=json.loads(p.read_text(encoding='utf-8'))
    print('built', d.get('built_at_utc'))
    print('cbonds', d.get('cbonds'))
    print('shares_crossed', d.get('shares_crossed'))
PY
echo RECREATE_DONE
