from pathlib import Path

from radar.corpus import parse_corpus
from radar.llm import KeywordClient
from radar.pipeline import evaluate, process_messages
from radar.signals import payment_status_level, silent_drawdown

DATA = Path(__file__).resolve().parents[1] / "data"
CORPUS = DATA / "synthetic_corpus.txt"


def test_empty_real_file_skips_instruction():
    msgs = parse_corpus((DATA / "e_disclosure_texts.txt").read_text(encoding="utf-8"))
    assert msgs == []


def test_parse_15_synthetic():
    msgs = parse_corpus(CORPUS.read_text(encoding="utf-8"))
    assert len(msgs) == 15
    assert msgs[0].issuer.startswith("ООО")
    assert msgs[0].published_at == "2026-11-10"
    assert "не исполнил" in msgs[0].text


def test_pipeline_quote_rate_on_synthetic():
    msgs = parse_corpus(CORPUS.read_text(encoding="utf-8"))
    cards = process_messages(msgs, KeywordClient())
    stats = evaluate(cards)
    assert stats["n"] == 15
    assert stats["fabrication_flags"] == 0
    assert stats["quote_rate"] >= 0.90
    assert stats["quote_ok"] and stats["fabric_ok"]
    events = [c for c in cards if c.event_type and c.event_type != "none"]
    assert all(c.verified for c in events)
    none = [c for c in cards if c.event_type == "none"]
    assert len(none) == 1


def test_silent_drawdown_yellow():
    prices = [100.0] * 15 + [100.0, 92.0, 84.0]  # −16% from 100
    s = silent_drawdown(prices)
    assert s.triggered and s.level == "yellow" and s.drop >= 0.15


def test_td_is_red():
    assert payment_status_level("TD") == "red"
    assert payment_status_level("E") is None
