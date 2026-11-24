from pathlib import Path

from radar.card import build_card
from radar.fabrication import check_fabrications
from radar.llm import KeywordClient, RealLLMClient
from radar.quote import verify_quote

FIX = Path(__file__).parent / "fixtures"
SRC = "Эмитент не выплатил купон.\nСумма 45 млн руб. к 10.11.2026."


def test_quote_present_accepted():
    r = verify_quote("не выплатил купон", SRC)
    assert r.ok and SRC[r.start:r.end] == "не выплатил купон"


def test_quote_absent_rejected():
    assert not verify_quote("выплата произведена", SRC).ok


def test_one_letter_changed_rejected():
    assert not verify_quote("не выплатил купен", SRC).ok


def test_whitespace_differences_accepted():
    r = verify_quote("купон.   Сумма\t45  млн", SRC)
    assert r.ok
    assert SRC[r.start:r.end] == "купон.\nСумма 45 млн"


def test_empty_quote_rejected():
    assert not verify_quote("", SRC).ok
    assert not verify_quote("  \n ", SRC).ok


def test_missing_word_rejected():
    assert not verify_quote("не купон", SRC).ok


def test_invented_amount_flagged():
    assert check_fabrications("Долг 99 млн руб.", SRC)


def test_invented_date_flagged():
    assert check_fabrications("Срок 11.11.2026", SRC)


def test_real_amount_and_date_ok():
    assert check_fabrications("45 000 000 руб. до 10 ноября 2026", SRC) == []


def test_real_client_without_key_does_not_crash():
    e = RealLLMClient(env={}).extract("текст")
    assert e.error == "ключ не задан" and e.event_type is None


def _card(name):
    text = (FIX / name).read_text(encoding="utf-8")
    assert "СИНТЕТИКА, не реальное сообщение" in text
    return text, build_card(text, KeywordClient(), "synthetic://" + name, "2026-11-24")


def test_fixture_default_red():
    text, c = _card("synthetic_1_default.txt")
    assert c.level == "red" and c.verified and c.warnings == []
    assert text[c.quote_position["start"]:c.quote_position["end"]] == c.quote


def test_fixture_offer_info_with_deadline():
    _, c = _card("synthetic_2_offer.txt")
    assert c.level == "info" and c.verified and c.deadline == "2026-12-15"


def test_fixture_price_yellow_no_deadline():
    _, c = _card("synthetic_3_price.txt")
    assert c.level == "yellow" and c.verified and c.deadline is None


def test_card_without_key_is_unverified():
    c = build_card("текст", RealLLMClient(env={}))
    assert not c.verified and any("ключ не задан" in w for w in c.warnings)


def test_bad_quote_makes_card_unverified():
    class Liar:
        def extract(self, text):
            from radar.llm import Extraction
            return Extraction(event_type="payment_default", quote="выдумка")
    c = build_card(SRC, Liar())
    assert not c.verified and c.quote == "" and c.quote_position is None
