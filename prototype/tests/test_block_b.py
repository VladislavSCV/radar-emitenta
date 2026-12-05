"""Тесты закрытия Блока B (проверка цитаты — главный ров).

B3: карточка «нет события» не выдаётся за проверенный факт.
B4: проверяются утверждения о типе события/эмитенте (на реальном документе).
B6: у карточки есть raw-текст и его sha256.
B7: quote-rate/precision считаются на реальных документах (n + отклонённые).
B8: метрика ложных тревог с определением и выборкой n.
"""
from pathlib import Path

import pytest

from radar.agent import _quiet_card, _card_from_event
from radar.card import Card, build_card, text_sha256
from radar.fabrication import check_fabrications
from radar.llm import KeywordClient
from radar.pulse import journal_from_cards
from radar.quotes_eval import evaluate_quotes
from radar.tinvest import BondEvent

ROOT = Path(__file__).resolve().parents[1]
REAL_DOCS = ROOT / "data" / "real_documents.txt"


def _ev(**kw) -> BondEvent:
    base = dict(instrument_id="uid-1", event_type="", execution="E",
                pay_date="2026-12-01T00:00:00", real_pay_date="",
                default_date="", note="", level=None)
    base.update(kw)
    return BondEvent(**base)


# ── B3 ──────────────────────────────────────────────────────────────────────
def test_quiet_card_is_not_verified_fact():
    card = _quiet_card("Тест", _ev(), "https://www.tbank.ru/invest/bonds/RU000A10C5Z7/")
    assert card.verified is False
    assert card.evidence == "api_execution_code"
    # строка из кода всё равно имеет хэш источника (аудит), но НЕ считается фактом документа
    assert card.sha256 == text_sha256(card.source_text)


# ── B4 ──────────────────────────────────────────────────────────────────────
pytestmark_real = pytest.mark.skipif(
    not REAL_DOCS.is_file(), reason="нет data/real_documents.txt")


@pytestmark_real
def test_b4_real_event_type_supported():
    text = REAL_DOCS.read_text(encoding="utf-8")
    assert check_fabrications("ПАО «МГКЛ» допустило технический дефолт",
                              text, event_type="technical_default") == []


@pytestmark_real
def test_b4_invented_event_type_flagged():
    text = REAL_DOCS.read_text(encoding="utf-8")
    flags = check_fabrications("Компания объявила о банкротстве",
                               text, event_type="bankruptcy")
    assert any("не подтверждён" in f for f in flags)


@pytestmark_real
def test_b4_invented_issuer_flagged():
    text = REAL_DOCS.read_text(encoding="utf-8")
    flags = check_fabrications("ПАО «Ромашка» сообщило о выплате купона",
                               text, issuer="ПАО «Ромашка»")
    assert any("эмитент" in f for f in flags)


def test_b4_backward_compatible_signature():
    src = "Эмитент не исполнил обязательство по выплате купона 12 млн руб."
    assert check_fabrications(src, src) == []


# ── B6 ──────────────────────────────────────────────────────────────────────
def test_b6_card_has_raw_text_and_sha256():
    text = "Эмитент не исполнил обязательство по выплате купона 12 млн руб. 10.11.2026."
    card = build_card(text, KeywordClient(), "https://example.org/doc")
    assert card.source_text == text
    assert len(card.sha256) == 64
    assert card.sha256 == text_sha256(text)


# ── B7 ──────────────────────────────────────────────────────────────────────
def test_b7_quote_eval_counts_real_and_lists_rejected():
    records = [
        {"issuer_name": "X", "quote": "дословная цитата",
         "source_text": "тут есть дословная цитата внутри", "event_type": "payment_default"},
        {"issuer_name": "Y", "quote": "выдуманная фраза",
         "source_text": "совсем другой текст", "event_type": "payment_default"},
        {"issuer_name": "Z", "quote": "", "source_text": "", "event_type": "none"},
    ]
    res = evaluate_quotes(records)
    assert res["n"] == 2            # карточка без текста/цитаты не входит
    assert res["verified"] == 1
    assert res["rejected_n"] == 1
    assert res["quote_rate"] == 0.5
    assert res["rejected"][0]["issuer"] == "Y"


# ── B8 ──────────────────────────────────────────────────────────────────────
def test_b8_false_alarms_with_channel_and_definition():
    cards = [Card(issuer_name="X", level="yellow", verified=True)]
    journal = journal_from_cards(cards, portfolio={}, channel={
        "pulled_relevant": 5, "verified_cards": 4})
    assert journal["false_alarms"] == 1
    assert journal["precision"] == 0.8
    assert journal["precision_n"] == 5
    assert "Ложная тревога" in journal["false_alarms_definition"]


def test_b8_false_alarms_none_without_channel():
    journal = journal_from_cards([Card(issuer_name="X")], portfolio={})
    assert journal["false_alarms"] is None
    assert "не считали" in journal["note"]


# ── B5 (bonus lock): _card_from_event uses passed https page_url ────────────
def test_b5_card_from_event_uses_https_page_url():
    # kind != alert → quiet card; source_url должен быть переданным https
    card = _card_from_event("Тест", _ev(), "quiet", "uid-1",
                            page_url="https://www.tbank.ru/invest/bonds/RU000A10C5Z7/")
    assert card.source_url.startswith("https://")
    assert not card.source_url.startswith("tinvest://")


# ── B7 (скоупы) + B8 (scope-метка) ──────────────────────────────────────────
def test_b7_quote_eval_scopes_channel_vs_media():
    records = [
        {"issuer_name": "D1", "quote": "цитата один", "source_text": "тут цитата один тут",
         "evidence": "disclosure_message"},
        {"issuer_name": "D2", "quote": "цитата два", "source_text": "тут цитата два тут",
         "evidence": "disclosure_message"},
        {"issuer_name": "M", "quote": "фраза сми", "source_text": "тут фраза сми тут",
         "evidence": "real_document"},
    ]
    res = evaluate_quotes(records)
    assert res["scopes"]["channel_disclosure"]["n"] == 2
    assert res["scopes"]["channel_disclosure"]["verified"] == 2
    assert res["scopes"]["real_document"]["n"] == 1
    assert res["scopes"]["all_reals"]["n"] == 3
    assert res["n"] == 3


def test_b8_precision_scope_names_channel():
    journal = journal_from_cards([Card(issuer_name="X")], portfolio={},
                                 channel={"pulled_relevant": 2, "verified_cards": 2,
                                          "source": "disclosure.ru (АК&М)"})
    assert "disclosure.ru" in journal["precision_scope"]
    assert journal["precision_n"] == 2
