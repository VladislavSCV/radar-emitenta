#!/bin/bash
set -euo pipefail
cd /home/vs/SCIENCE/Business/tb/prototype
python3 - <<'PY'
from pathlib import Path
p = Path('scripts/_remote_rebuild_watch.sh')
p.write_bytes(p.read_bytes().replace(b'\r\n', b'\n').replace(b'\r', b'\n'))
PY
scp -o BatchMode=yes -o ConnectTimeout=30 scripts/_remote_rebuild_watch.sh root@201.51.28.119:/tmp/_remote_rebuild_watch.sh
ssh -o BatchMode=yes -o ConnectTimeout=30 root@201.51.28.119 "tr -d '\r' </tmp/_remote_rebuild_watch.sh >/tmp/_rr.sh && bash /tmp/_rr.sh"
