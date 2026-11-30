from pathlib import Path

p = Path(__file__).resolve().parents[1] / "scripts" / "build_jury_demo.py"
text = p.read_text(encoding="utf-8")
old = "from radar.llm import choose_client  # noqa: E402\n"
new = "from radar.llm import KeywordClient, choose_client  # noqa: E402\n"
if old not in text:
    raise SystemExit("import not found")
text = text.replace(old, new, 1)

old2 = """        card = build_card(m.text, llm, m.source_url, m.published_at, m.issuer, hit.name)
        card = enrich_card(card, client, query)
        card = enrich_pulse_fields(card, client=llm)
        # если affect не прошёл из-за quote — для жюри оставим честно, но покажем verified если цитата ок
        cards.append(card)
"""
new2 = """        card = build_card(m.text, llm, m.source_url, m.published_at, m.issuer, hit.name)
        # если модель размыла объяснение — пересобираем keyword-клиентом для строгой цитаты
        if not card.verified or card.event_type in (None, "none"):
            card = build_card(m.text, KeywordClient(), m.source_url, m.published_at, m.issuer, hit.name)
        card = enrich_card(card, client, query)
        card = enrich_pulse_fields(card, client=llm)
        cards.append(card)
"""
if old2 not in text:
    raise SystemExit("build block not found")
text = text.replace(old2, new2, 1)
p.write_text(text, encoding="utf-8")
print("patched build_jury_demo")
