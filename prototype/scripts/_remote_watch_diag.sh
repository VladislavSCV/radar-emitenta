#!/bin/bash
set -euo pipefail
echo ---TOP---
docker top deploy-watch-1 || true
echo ---ENV_PY---
docker exec deploy-watch-1 python -c 'import os; print("unbuffered", os.environ.get("PYTHONUNBUFFERED")); print("cbonds_flags", os.environ.get("RADAR_CBONDS_ALLOW_STALE"), os.environ.get("RADAR_CBONDS_SHOW_UNMATCHED"))'
echo ---META---
python3 - <<'PY'
import json
from pathlib import Path
p=Path('/opt/radar/ui/build_meta.json')
if p.exists():
    d=json.loads(p.read_text(encoding='utf-8'))
    print({k:d.get(k) for k in ('built_at_utc','cbonds','shares_crossed','nsd') if k in d or True})
    print('cbonds', d.get('cbonds'))
    print('built', d.get('built_at_utc'))
else:
    print('no build_meta')
PY
echo DIAG_DONE
