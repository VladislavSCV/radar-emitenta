#!/usr/bin/env bash
set -euo pipefail
HOST=root@201.51.28.119
ssh -o BatchMode=yes "$HOST" bash <<'EOF'
set -euo pipefail
echo '==== mounts watch ===='
docker inspect deploy-watch-1 --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{"\n"}}{{end}}'
echo '==== mounts app ===='
docker inspect deploy-app-1 --format '{{range .Mounts}}{{.Source}} -> {{.Destination}}{{"\n"}}{{end}}'
echo '==== host freshness ===='
ls -la /opt/radar/src/radar/freshness.py || true
head -n 8 /opt/radar/src/radar/freshness.py || true
echo '==== in-container freshness ===='
docker exec deploy-watch-1 python -c 'import radar.freshness as f; import inspect; print(f.__file__); print("share", "previous_trading_day" in inspect.getsource(f.share_day_fresh)); print("bond_unseen_archive", "unseen" in inspect.getsource(f.bond_event_fresh))'
docker exec deploy-watch-1 head -n 40 /app/src/radar/freshness.py 2>/dev/null || docker exec deploy-watch-1 find / -name freshness.py 2>/dev/null | head
EOF
