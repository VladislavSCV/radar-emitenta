from datetime import date

from radar.freshness import (
    bond_event_fresh,
    disclosure_fresh,
    previous_trading_day,
    share_day_fresh,
)
from radar.telegram_demo import command_name, fresh_cards


def test_share_today_or_previous_session():
    monday = date(2026, 11, 30)
    assert previous_trading_day(monday) == date(2026, 11, 27)
    assert share_day_fresh(date(2026, 11, 30), monday)
    assert share_day_fresh(date(2026, 11, 27), monday)
    assert not share_day_fresh(date(2026, 11, 26), monday)
    assert not share_day_fresh(date(2026, 11, 20), monday)


def test_future_bond_schedule_is_not_fresh():
    today = date(2026, 11, 30)
    assert not bond_event_fresh(pay_date="2027-03-16T00:00:00Z", today=today, unseen=True)
    assert not bond_event_fresh(pay_date="2027-03-16", today=today, unseen=False)


def test_recent_bond_fact_not_archive():
    today = date(2026, 11, 30)
    assert bond_event_fresh(pay_date="2026-11-28", today=today, unseen=False)
    assert bond_event_fresh(default_date="2026-11-25", pay_date="2027-03-16", today=today)
    assert bond_event_fresh(real_pay_date="2026-11-30", pay_date="2027-03-16", today=today)
    # Старый график + «новый» отпечаток — всё равно нет
    assert not bond_event_fresh(pay_date="2026-10-01", today=today, unseen=True)
    assert not bond_event_fresh(pay_date="2026-10-01", today=today, unseen=False)


def test_disclosure_only_today():
    today = date(2026, 11, 30)
    assert disclosure_fresh("2026-11-30T12:00:00Z", today)
    assert not disclosure_fresh("2026-11-29", today)
    assert not disclosure_fresh("", today)


def test_feed_keeps_price_drops_stale_bonds():
    today = date(2026, 11, 30)
    cards = [
        {"ticker": "RU000A10C5Z7", "level": "red", "event_type": "payment_default", "source_date": "2027-03-16"},
        {"ticker": "OLD", "level": "red", "event_type": "payment_default", "source_date": "2026-10-01"},
        {"ticker": "AFLT", "level": "red", "event_type": "price_move", "source_date": "2026-11-20"},
        {"ticker": "IRAO", "level": "red", "event_type": "price_move", "source_date": "2026-11-27"},
        {"ticker": "CNRU", "level": "yellow", "event_type": "price_move", "source_date": "2026-11-30"},
        {
            "ticker": "DISC",
            "level": "red",
            "event_type": "issuer_message",
            "source_date": "2026-11-30",
            "source_url": "https://www.e-disclosure.ru/portal/event.aspx?EventId=1",
        },
        {
            "ticker": "OLDDISC",
            "level": "red",
            "event_type": "issuer_message",
            "source_date": "2026-11-20",
            "source_url": "https://www.e-disclosure.ru/portal/event.aspx?EventId=2",
        },
    ]
    kept = fresh_cards(cards, today)
    assert [c["ticker"] for c in kept] == ["IRAO", "CNRU", "DISC"]


def test_demo_commands():
    assert command_name("/demo") == "/demo"
    assert command_name("/signal@RadarBot") == "/signal"
    assert command_name("привет") == "привет"
