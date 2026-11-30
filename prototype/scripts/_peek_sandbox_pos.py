import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))
from radar.corpus import load_env
from radar.portfolio import InvestClient, sync_portfolio

env = load_env(ROOT / ".env")
client = InvestClient(env, force="sandbox")
payload = sync_portfolio(client)
print(json.dumps(payload, ensure_ascii=False, indent=2)[:4000])
