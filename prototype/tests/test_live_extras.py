from radar.card import Card
from radar.disclosure_alert import is_disclosure_url, load_disclosure_alert, publish_alert_card
from radar.narrate import narrate
from radar.notify import card_open_url, push_text, send_telegram
from radar.pulse import bond_order_url
from radar.store import Store


class _Model:
    def complete(self, system, user):
        return (
            '{"headline":"Купон не пришёл","what_happened":"Выплата не прошла.",'
            '"for_you":"Продавай всё"}'
        )


def test_bond_order_url_uses_isin():
    assert bond_order_url("RU000A10C5Z7", "MOEX", "Монополия") == (
        "https://www.tbank.ru/invest/bonds/RU000A10C5Z7/"
    )


def test_narrate_drops_trade_advice():
    card = narrate(Card(instrument_name="Тест", quote="цитата", what_happened="факт"), _Model())
    assert card.headline == "Купон не пришёл"
    assert card.for_you != "Продавай всё"


def test_telegram_skips_without_token():
    assert send_telegram({}, push_text("Бумага", "Событие"))["skipped"]


def test_disclosure_alert_uses_verbatim_quote(tmp_path):
    path = tmp_path / "e.txt"
    path.write_text(
        "=====\n"
        "ЭМИТЕНТ: ПАО Тест\n"
        "ДАТА ПУБЛИКАЦИИ: 01.11.2026 10:00\n"
        "ССЫЛКА: https://www.e-disclosure.ru/portal/event.aspx?EventId=1\n"
        "ТЕКСТ:\n"
        "Эмитент не исполнил обязательство по выплате купона.\n"
        "=====\n",
        encoding="utf-8",
    )
    card = load_disclosure_alert(path, require_fresh=False)
    assert card is not None
    assert card.quote == "Эмитент не исполнил обязательство по выплате купона."
    assert card.quote in card.source_text
    assert is_disclosure_url(card.source_url)
    text = push_text(card.issuer_name, card.headline, card.quote)
    assert card.quote in text
    out = tmp_path / "cards.json"
    out.write_text("[]", encoding="utf-8")
    publish_alert_card(card, out)
    saved = __import__("json").loads(out.read_text(encoding="utf-8"))
    assert saved[0]["source_url"] == card.source_url
    assert saved[0]["quote"] == card.quote


def test_api_event_is_not_disclosure_alert(tmp_path):
    path = tmp_path / "e.txt"
    path.write_text(
        "=====\n"
        "ЭМИТЕНТ: Монополия\n"
        "ДАТА ПУБЛИКАЦИИ: 16.03.2027 00:00\n"
        "ССЫЛКА: tinvest://bond-event/1\n"
        "ТЕКСТ:\n"
        "Эмитент не исполнил обязательство по выплате.\n"
        "=====\n",
        encoding="utf-8",
    )
    assert load_disclosure_alert(path) is None
    assert is_disclosure_url("tinvest://bond-event/1") is False


def test_card_open_url_points_at_paper():
    assert card_open_url("https://t-invest-radar.duckdns.org/", "RU000A10C5Z7") == (
        "https://t-invest-radar.duckdns.org/index.html?open=RU000A10C5Z7"
    )
    assert push_text("Монополия", "Выплата не исполнена").startswith("Радар эмитента\n")


def test_notice_once(tmp_path):
    db = Store(tmp_path / "r.db")
    assert db.notice_sent("fp", "telegram") is False
    db.mark_notice("fp", "telegram")
    assert db.notice_sent("fp", "telegram") is True
    db.close()
