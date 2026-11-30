from radar.card import Card
from radar.pulse import assistant_prompt, enrich_pulse_fields, ticker_for


def test_ticker_mgkl():
    assert ticker_for("МГКЛ") == "MGKL"


def test_assistant_prompt_has_no_trade_advice_words_forced():
    card = Card(
        issuer_name="МГКЛ",
        instrument_name="МГКЛ 001Р-04",
        level="red",
        headline="Не выплатил купон",
        quote="Эмитент не исполнил обязательство",
        source_url="https://www.tbank.ru/invest/bonds/RU000A106MV2/",
    )
    p = assistant_prompt(card)
    assert "МГКЛ" in p
    assert "Не давай торговых советов" in p


def test_enrich_pulse_fields():
    card = enrich_pulse_fields(Card(
        issuer_name="МГКЛ", level="red", headline="Не выплатил купон",
        verified=True, event_type="payment_default", quote="x",
    ))
    assert card.ticker == "MGKL"
    assert "tbank.ru/invest" in card.instrument_url
    assert card.assistant_prompt
    assert card.affects is True
    assert card.push_title.startswith("Радар")
    assert "Срочно" not in card.push_title
    assert card.post_facts
    assert 1 <= len(card.post_links) <= 3
    assert card.post_motivators
    assert not any("API" in (f.get("k") or "") for f in card.post_facts)
    assert card.holder_position and card.holder_position["in_portfolio"] is False
    assert card.holder_position["qty"] is None
    assert card.for_you
    assert card.for_you_source == "rules"
    assert "Срочно" not in card.level_label
    assert card.agent_assessment
    assert "summary" in card.agent_assessment
    assert "first_step" in card.agent_assessment
    assert "scenarios" in card.agent_assessment and len(card.agent_assessment["scenarios"]) == 3
    assert card.signal_story
    assert card.my_signals and card.my_signals["total"] >= 1
    assert card.event_thread and "title" in card.event_thread
    assert card.event_thread["comments"] == []
    assert card.trust_report and card.trust_report["quote_checked"] is True
    assert len(card.assistant_suggestions) == 3
