from radar.corpus import load_env
from radar.pipeline import ROOT
from radar.portfolio import sync_portfolio_mcp

env = load_env(ROOT / ".env")
try:
    port = sync_portfolio_mcp(env)
    print("ok", port.get("bonds_n"), port.get("favorites_bonds_n"), port.get("mode"))
except Exception as e:
    print(type(e).__name__, str(e)[:300])
