"""Блок E: дедуп и таксономия типов событий (E1/E2/E3)."""
import importlib.util
from pathlib import Path

from radar.levels import classify_level, event_family, event_priority

ROOT = Path(__file__).resolve().parents[1]
_spec = importlib.util.spec_from_file_location(
    "build_real_feed", ROOT / "scripts" / "build_real_feed.py"
)
brf = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(brf)


def test_put_right_is_yellow():
    assert classify_level("put_right") == "yellow"


def test_defaults_share_one_family():
    assert event_family("payment_default") == event_family("technical_default") == "default"
    assert event_family("payment_delay") == "default"


def test_payment_default_outranks_technical():
    assert event_priority("payment_default") > event_priority("technical_default")
    assert event_priority("bankruptcy") > event_priority("payment_default")


def test_dedup_keeps_one_highest_priority_per_paper_family():
    recs = [
        {"instrument_name": "X 001P", "event_type": "technical_default", "level": "red"},
        {"instrument_name": "X 001P", "event_type": "payment_default", "level": "red"},
        {"instrument_name": "X 001P", "event_type": "rating_action", "level": "yellow"},
    ]
    out = brf._dedup(recs)
    # семейство default → забирает payment_default (высший приоритет); rating отдельно
    assert len(out) == 2
    assert {r["event_type"] for r in out} == {"payment_default", "rating_action"}


def test_dedup_distinct_papers_not_merged():
    recs = [
        {"instrument_name": "A", "event_type": "technical_default", "level": "red"},
        {"instrument_name": "B", "event_type": "technical_default", "level": "red"},
    ]
    assert len(brf._dedup(recs)) == 2


def test_none_types_guard_present():
    assert "none" in brf._NONE_TYPES and "" in brf._NONE_TYPES
