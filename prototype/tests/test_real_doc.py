"""Тесты реального документа (прод-режим R1/A1).

Проверяем честный путь: реальный текст → ``build_card`` → дословная цитата →
пометка ``source: real_document`` + замер времени. Без синтеза ``_event_text``.
"""
from pathlib import Path

import pytest

from radar.disclosure_alert import load_disclosure_alert
from radar.llm import KeywordClient
from radar.quote import verify_quote
from radar.real_doc import (
    REAL_DOCS,
    feed_record,
    ingest,
    load_real_messages,
    select_document,
)

pytestmark = pytest.mark.skipif(
    not Path(REAL_DOCS).is_file(), reason="нет data/real_documents.txt"
)


def test_real_doc_message_has_instrument_and_source_kind():
    msgs = load_real_messages()
    assert msgs, "корпус реальных документов пуст"
    m = msgs[0]
    assert m.instrument, "у реального документа должен быть ВЫПУСК"
    assert m.source_kind in {"media", "disclosure", "api", "document"}


def test_real_doc_produces_verified_card_from_real_text():
    message = select_document()
    card, timing = ingest(message, client=KeywordClient())

    assert card.verified is True
    assert card.level == "red"
    assert card.event_type == "technical_default"
    # цитата — дословный фрагмент реального текста (не синтез)
    assert card.quote and card.quote in message.text
    assert verify_quote(card.quote, message.text).ok is True
    # замер времени и провенанс присутствуют
    assert timing["delta_s"] >= 0
    assert len(timing["sha256"]) == 64
    assert timing["source_kind"] == message.source_kind
    assert timing["t0_utc"] and timing["t1_utc"]


def test_feed_record_tags_real_document():
    message = select_document()
    card, timing = ingest(message, client=KeywordClient())
    record = feed_record(card, message, timing)

    assert record["source"] == "real_document"
    assert record["source_kind"] == message.source_kind
    assert record["sha256"] == timing["sha256"]
    assert record["ingest"]["delta_s"] == timing["delta_s"]
    # честная пометка, что источник — СМИ, а не ЦРКИ
    assert any("СМИ" in u for u in record["unknown"])


def test_default_load_disclosure_alert_ignores_real_media_doc():
    # По умолчанию: только свежее (сегодня МСК) раскрытие e-disclosure.
    assert load_disclosure_alert(REAL_DOCS) is None


def test_relaxed_load_disclosure_alert_returns_real_card():
    card = load_disclosure_alert(
        REAL_DOCS, require_fresh=False, allow_non_disclosure=True
    )
    assert card is not None
    assert card.verified is True
    assert card.quote in card.source_text
