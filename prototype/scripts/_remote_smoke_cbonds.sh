#!/bin/bash
set -euo pipefail
cd /opt/radar
echo ---PS---
docker compose --env-file deploy/db.env -f deploy/docker-compose.prod.yml ps
echo ---ARGS---
docker inspect deploy-watch-1 --format='{{json .Config.Cmd}}'
echo
echo ---CBONDS_ONLY---
docker exec deploy-watch-1 python - <<'PY'
import json, os
from pathlib import Path

def load_env(path="/app/.env"):
    env = dict(os.environ)
    p = Path(path)
    if not p.is_file():
        # compose injects env; also try /opt mount — usually env_file into process
        return env
    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
        line=line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k,v=line.split("=",1)
        env.setdefault(k.strip(), v.strip())
    return env

# minimal store stub
class Store:
    def __init__(self):
        self._seen={}
        self._notice=set()
    def get_seen(self, iid):
        return self._seen.get(iid)
    def upsert_seen(self, iid, name, fp, kind):
        self._seen[iid]={"fingerprint":fp,"kind":kind,"name":name}
    def notice_sent(self, fp, channel):
        return (fp, channel) in self._notice
    def mark_notice(self, fp, channel):
        self._notice.add((fp, channel))

from radar.cbonds_watch import scan_cbonds_defaults
env = dict(os.environ)
# ensure demo flags if compose passed them
for k,v in {
    "RADAR_CBONDS_SHOW_UNMATCHED":"1",
    "RADAR_CBONDS_ALLOW_STALE":"1",
    "CBONDS_LOGIN": env.get("CBONDS_LOGIN") or "test",
    "CBONDS_PASSWORD": env.get("CBONDS_PASSWORD") or "test",
}.items():
    env.setdefault(k,v)
rep = scan_cbonds_defaults(env, {"favorites":[], "bonds":[]}, Store(), limit=5)
out = {
    "ok": rep.get("ok"),
    "skipped": rep.get("skipped"),
    "checked": rep.get("checked"),
    "alerts": len(rep.get("alerts") or []),
    "telegram": [
        {
            "paper": r.get("paper"),
            "ok": r.get("ok"),
            "skipped": r.get("skipped"),
            "error": (str(r.get("error") or ""))[:120],
            "source": r.get("source"),
        }
        for r in (rep.get("telegram") or [])
    ],
    "errors": rep.get("errors"),
    "allow_stale": rep.get("allow_stale"),
    "allow_unmatched": rep.get("allow_unmatched"),
    "levels": [c.level for c in (rep.get("alerts") or [])][:5],
}
print(json.dumps(out, ensure_ascii=False, indent=2))
PY
echo ---WATCH_LOGS---
docker logs --tail 40 deploy-watch-1 2>&1 || true
echo ---SITE---
curl -sS -o /dev/null -w '%{http_code}\n' https://t-invest-radar.duckdns.org/
echo ---TG---
curl -sS -o /dev/null -w '%{http_code}\n' --connect-timeout 8 https://api.telegram.org/ || echo TG_NET_FAIL
echo SMOKE_DONE
