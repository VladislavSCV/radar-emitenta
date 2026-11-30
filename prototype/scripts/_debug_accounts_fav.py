import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from radar.corpus import load_env
from radar.portfolio import InvestClient

env = load_env(ROOT / ".env")
client = InvestClient(env, force="prod")

# all statuses
for status in ("ACCOUNT_STATUS_ALL", "ACCOUNT_STATUS_OPEN", ""):
    body = {"status": status} if status else {}
    try:
        data = client.call("UsersService/GetAccounts", body)
        accs = data.get("accounts") or data if isinstance(data, dict) else data
        if isinstance(accs, list):
            print(json.dumps({"status_filter": status or "default", "n": len(accs), "types": [a.get("type") for a in accs], "names": [a.get("name") for a in accs]}, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"status_filter": status, "err": str(e)}, ensure_ascii=False))

# favorites attempts
for method, body in [
    ("InstrumentsService/GetFavorites", {}),
    ("InstrumentsService/GetFavorites", {"groupId": ""}),
    ("UsersService/GetInfo", {}),
]:
    try:
        data = client.call(method, body)
        if isinstance(data, dict):
            keys = list(data.keys())
            fav = data.get("favoriteInstruments") or data.get("instruments") or data.get("favorites")
            print(json.dumps({
                "method": method,
                "keys": keys,
                "fav_n": len(fav) if isinstance(fav, list) else None,
                "sample": (fav or [])[:8] if isinstance(fav, list) else str(data)[:200],
            }, ensure_ascii=False, indent=2)[:1500])
        else:
            print(json.dumps({"method": method, "type": type(data).__name__}, ensure_ascii=False))
    except Exception as e:
        print(json.dumps({"method": method, "err": str(e)}, ensure_ascii=False))
