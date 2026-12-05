"""Оффлайн-тесты портфельных алертов (без сети).

Проверяем: профиль (real/test/auto) и индекс по ISIN, матчинг «только бумаги
профиля», поля алерта/уведомления, честную пометку заготовки ДЕМО и то, что
`pull_alerts` оставляет только совпадения с профилем и не падает при пустом
совпадении (тогда demo_fallback_used=True).
"""
from __future__ import annotations

import json

import radar.alerts as al
from radar.card import Card


def _write(path, payload):
    path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")


def test_load_profile_prefers_real_then_test(tmp_path):
    real = tmp_path / "real.json"
    test = tmp_path / "test.json"
    _write(real, {"synced": True, "portfolio_total_rub": 100,
                  "bonds": [{"isin": "RU_REAL", "ticker": "R", "qty": 5, "value_rub": 100}],
                  "favorites": []})
    _write(test, {"synced": True, "portfolio_total_rub": 10,
                  "bonds": [{"isin": "RU_TEST", "qty": 1}],
                  "favorites": [{"isin": "RU_FAV"}]})

    p_real = al.load_profile("real", portfolio_path=real, test_path=test)
    assert p_real["kind"] == "real"
    assert set(p_real["isins"]) == {"RU_REAL"}
    assert p_real["bonds_n"] == 1

    p_test = al.load_profile("test", portfolio_path=real, test_path=test)
    assert p_test["kind"] == "test"
    assert set(p_test["isins"]) == {"RU_TEST", "RU_FAV"}
    assert p_test["favorites_n"] == 1

    # auto: real есть → берём real
    assert al.load_profile("auto", portfolio_path=real, test_path=test)["kind"] == "real"
    # auto: real пуст → падаем на test
    empty = tmp_path / "empty.json"
    _write(empty, {"bonds": [], "favorites": []})
    assert al.load_profile("auto", portfolio_path=empty, test_path=test)["kind"] == "test"


def test_match_bonds_only_profile_isins():
    profile = {"isins": {"RU1": {"in_portfolio": True, "qty": 10, "ticker": "A"},
                         "RU2": {"in_favorites": True, "qty": 0, "ticker": "B"}}}
    bonds = [
        {"isin": "RU1", "secid": "S1", "shortname": "Первый"},
        {"isin": "RU9", "secid": "S9", "shortname": "Чужой"},
        {"isin": "ru2", "secid": "S2", "shortname": "Второй"},  # регистр не важен
    ]
    matched = al.match_bonds(bonds, profile)
    assert [m["isin"] for m in matched] == ["RU1", "RU2"]
    assert matched[0]["in_portfolio"] is True
    assert matched[1]["in_favorites"] is True


def test_build_alert_fields_and_notification():
    record = {"issuer_name": "АО «Тест»", "level": "red", "event_type": "technical_default",
              "headline": "Признаки технического дефолта", "quote": "цитата",
              "verified": True, "disclosure": {"message_id": "42", "url": "http://x",
                                               "date": "2026-12-03"}}
    matched = [{"isin": "RU1", "shortname": "Тест 001P-01", "in_portfolio": True}]
    alert = al.build_alert(record, matched, {"kind": "test"})
    assert alert["id"] == "42" and alert["priority"] == 3 and alert["demo"] is False
    assert alert["bonds_matched_n"] == 1
    assert "Тест 001P-01" in alert["notification"]["title"]
    assert "в портфеле" in alert["notification"]["body"]
    # карточка разбора для приложения: цитата/что случилось из карточки раскрытия
    assert alert["card"]["quote"] == "цитата"
    assert alert["card"]["what_happened"] == "Признаки технического дефолта"
    assert alert["card"]["source_url"] == "http://x"
    assert alert["card"]["verified"] is True


def test_demo_fallback_is_clearly_demo():
    fb = al.demo_fallback({"kind": "test"})
    assert fb["demo"] is True
    assert fb["notification"]["title"].startswith("Радар")
    assert fb["card"]["evidence"] == "demo_corpus"
    assert fb["card"]["quote"]


def _fake_card():
    return Card(issuer_name="АО «Икс»", instrument_name="Икс 1", level="red",
                event_type="technical_default", headline="Дефолт", quote="цитата",
                verified=True)


def test_pull_alerts_keeps_only_profile_matches(tmp_path, monkeypatch):
    prof = tmp_path / "prof.json"
    _write(prof, {"synced": True, "bonds": [{"isin": "RU1", "ticker": "A", "qty": 10}],
                  "favorites": []})
    monkeypatch.setattr(al, "PORTFOLIO_PATH", prof)
    monkeypatch.setattr(al, "TEST_PROFILE_PATH", prof)

    feed = [{"id": "42", "issuer": "Икс", "date": "2026-12-03", "event": "неисполнение",
             "event_type": "technical_default", "level": "red", "relevant": True,
             "url": "http://x"}]
    monkeypatch.setattr(al, "poll_feed", lambda limit, only_relevant: feed)
    monkeypatch.setattr(al, "_http_get", lambda url: (200, "", "<html>"))

    card = _fake_card()

    def fake_build(item, page, client=None):
        return card, {"quote_ok": True, "verified": True, "inn": "1", "message_id": item["id"],
                      "sha256": "0" * 64, "t0_utc": "t0", "t1_utc": "t1", "delta_s": 0.01}, {}

    monkeypatch.setattr(al, "build_message_card", fake_build)
    monkeypatch.setattr(al, "moex_bonds_for_issuer",
                        lambda name, inn=None: [
                            {"isin": "RU1", "secid": "S1", "shortname": "Моя бумага"},
                            {"isin": "RU9", "secid": "S9", "shortname": "Чужая"}])

    out = tmp_path / "alerts.json"
    summary = al.pull_alerts(limit=20, source="test", out_path=out)
    assert summary["ok"] is True and summary["alerts"] == 1
    data = json.loads(out.read_text(encoding="utf-8"))
    alert = data["alerts"][0]
    assert [m["isin"] for m in alert["matched"]] == ["RU1"]  # чужой RU9 отфильтрован
    assert data["demo_fallback"]["demo"] is True


def test_pull_alerts_no_match_uses_demo_fallback(tmp_path, monkeypatch):
    prof = tmp_path / "prof.json"
    _write(prof, {"bonds": [{"isin": "RU_NONE", "qty": 1}], "favorites": []})
    monkeypatch.setattr(al, "PORTFOLIO_PATH", prof)
    monkeypatch.setattr(al, "TEST_PROFILE_PATH", prof)
    feed = [{"id": "7", "issuer": "Икс", "date": "2026-12-03", "event": "неисполнение",
             "event_type": "technical_default", "level": "red", "relevant": True,
             "url": "http://x"}]
    monkeypatch.setattr(al, "poll_feed", lambda limit, only_relevant: feed)
    monkeypatch.setattr(al, "_http_get", lambda url: (200, "", "<html>"))
    monkeypatch.setattr(al, "build_message_card",
                        lambda item, page, client=None: (
                            _fake_card(),
                            {"quote_ok": True, "verified": True, "inn": "1",
                             "message_id": "7", "sha256": "0" * 64,
                             "t0_utc": "t0", "t1_utc": "t1", "delta_s": 0.01}, {}))
    monkeypatch.setattr(al, "moex_bonds_for_issuer",
                        lambda name, inn=None: [{"isin": "RU_OTHER", "shortname": "Не моя"}])

    out = tmp_path / "alerts.json"
    summary = al.pull_alerts(limit=20, source="test", out_path=out)
    assert summary["alerts"] == 0 and summary["demo_fallback_used"] is True
