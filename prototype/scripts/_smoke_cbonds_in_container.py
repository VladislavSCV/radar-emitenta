import json
import os

from radar.cbonds_watch import scan_cbonds_defaults


class Store:
    def __init__(self):
        self._seen = {}
        self._notice = set()

    def get_seen(self, iid):
        return self._seen.get(iid)

    def upsert_seen(self, iid, name, fp, kind):
        self._seen[iid] = {"fingerprint": fp, "kind": kind, "name": name}

    def notice_sent(self, fp, channel):
        return (fp, channel) in self._notice

    def mark_notice(self, fp, channel):
        self._notice.add((fp, channel))


env = dict(os.environ)
env.setdefault("RADAR_CBONDS_SHOW_UNMATCHED", "1")
env.setdefault("RADAR_CBONDS_ALLOW_STALE", "1")
env.setdefault("CBONDS_LOGIN", env.get("CBONDS_LOGIN") or "test")
env.setdefault("CBONDS_PASSWORD", env.get("CBONDS_PASSWORD") or "test")
rep = scan_cbonds_defaults(env, {"favorites": [], "bonds": []}, Store(), limit=5)
print(
    json.dumps(
        {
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
            "headlines": [c.headline for c in (rep.get("alerts") or [])][:3],
        },
        ensure_ascii=False,
        indent=2,
    )
)
