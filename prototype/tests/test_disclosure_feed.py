"""Оффлайн-тесты живого канала раскрытий (disclosure.ru / АК&М).

Проверяем чистые функции парсинга и сборку verified-карточки на локальной
фикстуре HTML (без сети): разбор ленты, классификацию дефолт-релевантных
событий, извлечение дословного текста/ИНН и отсечение навигации и подвала.
Ключевой регресс: «Опубликованные сообщения эмитентов» встречается и в боковом
меню; текст сообщения должен начинаться с ЗАГОЛОВКА контента (последнее
вхождение), а не с навигации.
"""
from __future__ import annotations

from radar.disclosure_feed import (
    _clean_issuer,
    build_message_card,
    classify_event,
    feed_record,
    parse_index,
    parse_message,
)
from radar.llm import KeywordClient

INDEX_HTML = """
<table>
<tr><td>02.12.2026</td><td><a href="/rus/corpnews/news.shtml?newsisn=777001">
АО &#034;ТЕСТ&#034; - Возникновение у владельцев облигаций эмитента права требовать от эмитента досрочного погашения</a></td></tr>
<tr><td>02.12.2026</td><td><a href="/rus/corpnews/news.shtml?newsisn=777002">
АО &#034;ФОН&#034; - Проведение заседания совета директоров (наблюдательного совета)</a></td></tr>
</table>
"""

# Страница сообщения: сначала НАВИГАЦИЯ с тем же текстом «опубликованные
# сообщения эмитентов», затем заголовок контента, затем текст и подвал.
MESSAGE_HTML = """
<div class="menu">Система раскрытия Раскрытие информации Страницы эмитентов
Опубликованные сообщения эмитентов Отчётность эмитентов Лента новостей АК&amp;М
О Системе Об агентстве Контакты</div>
<div class="content">КОРПОРАТИВНЫЕ НОВОСТИ --&gt; ОПУБЛИКОВАННЫЕ СООБЩЕНИЯ ЭМИТЕНТОВ
АО &#034;ТЕСТ&#034; - Возникновение у владельцев облигаций эмитента права требовать от
эмитента досрочного погашения принадлежащих им облигаций
Возникновение у владельцев облигаций эмитента права требовать от эмитента
досрочного погашения принадлежащих им облигаций
1. Общие сведения
1.1. Полное наименование эмитента: Акционерное общество &#034;ТЕСТ&#034;
1.4. Идентификационный номер налогоплательщика (ИНН) эмитента (при наличии): 1234567890
</div>
<div class="footer">За содержание сообщения информационное агентство ответственности
не несет. Copyright © 1996-2024, AK&amp;M</div>
"""


def test_parse_index_extracts_issuer_event_and_flags():
    items = parse_index(INDEX_HTML, limit=20)
    assert len(items) == 2
    first, second = items
    # эмитент очищен от HTML-сущностей
    assert first["issuer"] == 'АО "ТЕСТ"'
    assert first["event"].startswith("Возникновение у владельцев облигаций")
    assert first["event_type"] == "put_right" and first["relevant"] is True
    assert first["id"] == "777001"
    # заседание совета директоров — фон, не сигнал
    assert second["issuer"] == 'АО "ФОН"'
    assert second["relevant"] is False and second["event_type"] == "other"


def test_classify_event_default_relevant_vs_background():
    assert classify_event("Неисполнение обязательств по облигациям")[2] is True
    assert classify_event("Возникновение технического дефолта")[2] is True
    assert classify_event("Присвоение или изменение рейтинга")[0] == "rating"
    assert classify_event("Проведение заседания совета директоров")[2] is False
    assert classify_event("Стоимость чистых активов")[2] is False


def test_clean_issuer_strips_legal_form_and_quotes():
    assert _clean_issuer('АО "МОНОПОЛИЯ"') == "МОНОПОЛИЯ"
    assert _clean_issuer("Публичное акционерное общество «Ромашка»") == "Ромашка"


def test_parse_message_starts_at_content_keeps_title_extracts_inn_cuts_footer():
    item = parse_index(INDEX_HTML, limit=1)[0]
    parsed = parse_message(MESSAGE_HTML, item)
    text = parsed["text"]
    # начинается с заголовка контента, а не с бокового меню
    assert text.startswith('АО "ТЕСТ" - Возникновение')
    assert "Отчётность эмитентов" not in text  # навигация отрезана
    assert "За содержание сообщения" not in text  # подвал отрезан
    # заголовок события сохранён (нужен для дословной цитаты)
    assert "Возникновение у владельцев облигаций эмитента права требовать" in text
    assert parsed["inn"] == "1234567890"


def test_build_message_card_verified_offline():
    item = parse_index(INDEX_HTML, limit=1)[0]
    card, timing, parsed = build_message_card(item, MESSAGE_HTML, client=KeywordClient())
    assert card.verified is True
    assert timing["verified"] is True and timing["quote_ok"] is True
    assert card.quote and card.quote in parsed["text"]
    assert card.evidence == "disclosure_message"
    assert timing["message_id"] == "777001"
    assert timing["inn"] == "1234567890"
    assert len(timing["sha256"]) == 64


def test_feed_record_tags_disclosure_feed():
    item = parse_index(INDEX_HTML, limit=1)[0]
    card, timing, _ = build_message_card(item, MESSAGE_HTML, client=KeywordClient())
    rec = feed_record(card, item, timing, bonds=[])
    assert rec["source"] == "disclosure_feed"
    assert rec["evidence"] == "disclosure_message"
    assert rec["disclosure"]["message_id"] == "777001"
    assert rec["ingest"]["quote_ok"] is True
