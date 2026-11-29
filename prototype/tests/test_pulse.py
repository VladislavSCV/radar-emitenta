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
    assert "Открыть пост" in card.push_body
