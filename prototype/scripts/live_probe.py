"""Прогон одного живого события CALL/просрочка — что видит LLM и keyword."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from radar.corpus import load_corpus, load_env  # noqa: E402
from radar.card import build_card  # noqa: E402
from radar.llm import KeywordClient, choose_client  # noqa: E402
from radar.pulse import enrich_pulse_fields  # noqa: E402
from radar.enrich import enrich_card  # noqa: E402
from radar.tinvest import SandboxClient  # noqa: E402

env = load_env(ROOT / ".env")
msgs = load_corpus(ROOT / "data" / "sandbox_events.txt")
interesting = [m for m in msgs if "CALL" in m.text or "просроч" in m.text.lower()]
print("interesting", len(interesting))
if not interesting:
    raise SystemExit(1)

m = interesting[0]
print("--- TEXT ---")
print(m.text)
print("--- KEYWORD ---")
k = build_card(m.text, KeywordClient(), m.source_url, m.published_at, m.issuer)
print(json.dumps({
    "event_type": k.event_type, "level": k.level, "verified": k.verified,
    "quote": k.quote, "warnings": k.warnings, "headline": k.headline,
}, ensure_ascii=False, indent=2))

print("--- LLM ---")
llm = choose_client(env, "llm")
c = build_card(m.text, llm, m.source_url, m.published_at, m.issuer)
print(json.dumps({
    "event_type": c.event_type, "level": c.level, "verified": c.verified,
    "quote": c.quote, "warnings": c.warnings, "headline": c.headline,
    "what_happened": c.what_happened,
}, ensure_ascii=False, indent=2))

c = enrich_pulse_fields(c)
try:
    sb = SandboxClient(env)
    c = enrich_card(c, sb, "МГКЛ")
    c = enrich_pulse_fields(c)
except Exception as e:
    print("enrich err", e)

out = {
    "affects": c.affects,
    "push_title": c.push_title,
    "push_body": c.push_body,
    "ticker": c.ticker,
    "instrument_url": c.instrument_url,
    "last_price": c.last_price,
    "assistant_prompt": c.assistant_prompt[:180] + "…",
}
print("--- PULSE ---")
print(json.dumps(out, ensure_ascii=False, indent=2))

# сохранить одну карточку для UI, даже если quote слабоват — покажем честно
from dataclasses import asdict
Path(ROOT / "ui" / "cards.json").write_text(
    json.dumps([asdict(enrich_pulse_fields(c))], ensure_ascii=False, indent=2),
    encoding="utf-8",
)
print("wrote ui/cards.json n=1")
