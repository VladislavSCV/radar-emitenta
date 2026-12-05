from radar.cbonds_watch import build_cbonds_card
from radar.sources.cbonds import CbondsDefault, CbondsHit, hits_to_messages
from radar.sources.tinvest_events import events_to_messages
from radar.tinvest import BondEvent


def test_td_event_becomes_message():
    ev = BondEvent(
        instrument_id="uid",
        event_type="EVENT_TYPE_CPN",
        execution="TD",
        pay_date="2026-11-19T00:00:00Z",
        real_pay_date="",
        default_date="",
        note="test",
        level="red",
    )
    msgs = events_to_messages("МГКЛ", [ev])
    assert len(msgs) == 1
    assert "Задержка выплаты" in msgs[0].text
    assert "GetBondEvents" in msgs[0].text
    assert "не текст сообщения центра раскрытия" in msgs[0].text.lower()
    assert msgs[0].issuer == "МГКЛ"


def test_cbonds_hit_becomes_message():
    msgs = hits_to_messages(
        [CbondsHit(emission_id="1", isin="RU000A0JX0J2", emitent="Тест Эмитент", raw={})]
    )
    assert len(msgs) == 1
    assert "Cbonds" in msgs[0].text
    assert "RU000A0JX0J2" in msgs[0].text
    assert msgs[0].issuer == "Тест Эмитент"


def test_cbonds_default_becomes_red_card():
    row = CbondsDefault(
        default_id="19091",
        emission_id="914395",
        isin="USL4441RAC09",
        emitent="",
        status="Дефолт",
        kind="Ковенант",
        announcement_date="2024-01-25",
        default_date="2024-02-25",
        raw={},
    )
    card = build_cbonds_card(row, matched=False)
    assert card.verified
    assert card.level == "red"
    assert card.event_type == "payment_default"
    assert card.source_url.startswith("cbonds://")
    assert "не ЦРКИ" in " ".join(card.unknown)
    assert card.quote in card.source_text
