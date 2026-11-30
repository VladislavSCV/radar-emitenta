from radar.quote import verify_quote
from radar.shares import build_share_card, fx_level, price_sentence, share_fingerprint, share_level


def test_share_threshold():
    assert share_level(2.9) is None
    assert share_level(-2.9) is None
    assert share_level(-3) == "yellow"
    assert share_level(-5) == "red"
    assert share_level(-5.1) == "red"
    assert share_level(3) == "yellow"
    assert share_level(4) == "yellow"


def test_fx_threshold():
    assert fx_level(0.9) is None
    assert fx_level(-0.9) is None
    assert fx_level(1) == "yellow"
    assert fx_level(-1) == "yellow"
    assert fx_level(-2) == "red"
    assert fx_level(2) == "yellow"


def test_share_card_quote_matches_candles():
    card = build_share_card(
        name="Газпром",
        ticker="GAZP",
        instrument_id="uid-1",
        day="2026-11-28",
        prev=100,
        last=97,
        pct=-3,
    )
    assert card is not None
    assert card.level == "yellow"
    assert card.for_you_source == "rules"
    assert card.holder_position["in_portfolio"] is False
    assert card.holder_position["in_favorites"] is True
    assert "qty" not in card.holder_position
    sentence = price_sentence(100, 97, -3)
    assert card.quote == sentence
    assert verify_quote(card.quote, card.source_text).ok
    assert "покупай" not in (card.for_you or "").lower()
    assert "продавай" not in (card.for_you or "").lower()
    assert share_fingerprint("GAZP", "2026-11-28", -3) == "share|GAZP|2026-11-28|-3.00"


def test_quiet_move_has_no_card():
    assert build_share_card(
        name="Сбербанк", ticker="SBER", instrument_id="uid",
        day="2026-11-28", prev=100, last=102.9, pct=2.9,
    ) is None
