from radar.quote import verify_quote
from radar.shares import (
    build_share_card,
    fx_level,
    match_dividend_for_move,
    price_sentence,
    share_fingerprint,
    share_level,
)
from radar.tinvest import ShareDividend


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
        prev_day="2026-11-27",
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
    assert card.explain is not None
    assert card.explain["cause_kind"] == "unknown"
    assert "нет" in (card.explain.get("cause") or "").lower()
    assert "не сообщение эмитента" not in (card.explain.get("what") or "").lower()
    assert share_fingerprint("GAZP", "2026-11-28", -3) == "share|GAZP|2026-11-28|down"
    assert share_fingerprint("GAZP", "2026-11-28", -3.47) == share_fingerprint("GAZP", "2026-11-28", -3.25)


def test_dividend_gap_explain_when_dates_match():
    div = ShareDividend(
        amount=33.0,
        currency="rub",
        payment_date="2026-12-14T00:00:00Z",
        declared_date="2026-11-20T00:00:00Z",
        last_buy_date="2026-11-27T00:00:00Z",
        record_date="2026-11-30T00:00:00Z",
        dividend_type="Regular Cash",
        close_price=None,
        yield_value=None,
    )
    card = build_share_card(
        name="Циан",
        ticker="CNRU",
        instrument_id="uid-cian",
        day="2026-11-30",
        prev_day="2026-11-27",
        prev=806.80,
        last=778.80,
        pct=-3.47,
        dividends=[div],
    )
    assert card is not None
    assert card.explain["cause_kind"] == "dividend_gap"
    assert "33" in card.explain["cause"]
    assert "мы пишем это только" not in (card.explain.get("cause") or "").lower()
    assert "не сообщение эмитента" not in (card.explain.get("what") or "").lower()
    assert any("14" in (d.get("v") or "") for d in card.explain["dates"])
    assert any("Выплата дивиденда" in x for x in card.explain["context"])
    assert any("tbank.ru/invest/stocks/CNRU" in (L.get("url") or "") for L in card.explain["links"])
    blob = (card.explain["what"] + card.explain["cause"] + card.explain["next_step"]).lower()
    assert "покупай" not in blob and "продавай" not in blob and "докуп" not in blob
    assert "реестр" in blob or "last buy" in blob
    assert card.agent_assessment is not None
    assert "last buy" in (card.agent_assessment.get("first_step") or "").lower() or "реестр" in (card.agent_assessment.get("first_step") or "").lower()
    assert "открыть бумагу" in (card.agent_assessment.get("next_step") or "").lower() or "спросить ai" in (card.agent_assessment.get("next_step") or "").lower()


def test_no_fake_dividend_without_date_match():
    div = ShareDividend(
        amount=33.0,
        currency="rub",
        payment_date="2026-12-14T00:00:00Z",
        declared_date="2026-01-01T00:00:00Z",
        last_buy_date="2026-01-10T00:00:00Z",
        record_date="2026-01-12T00:00:00Z",
        dividend_type="Regular Cash",
        close_price=None,
        yield_value=None,
    )
    assert match_dividend_for_move(
        day="2026-11-30", prev_day="2026-11-27", prev=806.8, pct=-3.47, dividends=[div],
    ) is None


def test_quiet_move_has_no_card():
    assert build_share_card(
        name="Сбербанк", ticker="SBER", instrument_id="uid",
        day="2026-11-28", prev=100, last=102.9, pct=2.9,
    ) is None
