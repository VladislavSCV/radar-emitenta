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
    assert msgs[0].issuer == "МГКЛ"
