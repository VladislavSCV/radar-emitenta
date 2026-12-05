from datetime import date

from radar.nsd_watch import (
    favorite_needles,
    is_nsd_source_url,
    message_matches_favorites,
    scan_nsd_disclosures,
)
from radar.sources.nsd import NsdMessage, news_to_messages, nsd_fingerprint, nsd_status


def test_nsd_status_without_key():
    st = nsd_status({})
    assert st["ok"] is False
    assert st["auth_configured"] is False
    assert "NSD_API_KEY" in st["note"]


def test_news_to_messages_extracts_issuer_and_text():
    items = [{
        "id": 42,
        "title_ru": "Неисполнение обязательств",
        "body_ru": "<p>Эмитент <b>ТестБонд</b> не исполнил выплату купона.</p>",
        "pub_date": "2026-11-30",
        "ca_type": "INTR",
        "data": {
            "link": "https://nsd.ru/ru/news/42",
            "organizations": [{"name_ru": "ТестБонд АО"}],
            "securities": [{"ticker": "TBOND", "isin": "RU000A0TEST"}],
        },
    }]
    msgs = news_to_messages(items)
    assert len(msgs) == 1
    assert "ТестБонд" in msgs[0].issuer
    assert "Неисполнение" in msgs[0].text
    assert "nsd.ru" in msgs[0].source_url
    assert nsd_fingerprint(msgs[0]).startswith("nsd|42|2026-11-30")


def test_favorite_match():
    port = {"favorites": [{"ticker": "TBOND", "name": "ТестБонд АО", "instrument_type": "bond"}]}
    needles = favorite_needles(port)
    msg = NsdMessage(
        issuer="ТестБонд АО",
        published_at="2026-11-30",
        source_url="nsd://news/1",
        text="По выпуску TBOND зафиксирована задержка выплаты купона.",
        index=0,
        nsd_id="1",
        ticker_hints=["TBOND"],
    )
    assert message_matches_favorites(msg, needles)
    assert not message_matches_favorites(msg, ["СБЕР"])


def test_scan_without_key_does_not_raise():
    class DummyStore:
        def get_seen(self, _id):
            return None

        def upsert_seen(self, *a, **k):
            return None

        def notice_sent(self, *a, **k):
            return False

        def mark_notice(self, *a, **k):
            return None

    report = scan_nsd_disclosures({}, {"favorites": []}, DummyStore())
    assert report["skipped"] == "no_nsd_key"
    assert report["alerts"] == []


def test_nsd_url_helper():
    assert is_nsd_source_url("nsd://news/1")
    assert is_nsd_source_url("https://nsddata.ru/ru/news/1")
    assert not is_nsd_source_url("https://www.e-disclosure.ru/x")
