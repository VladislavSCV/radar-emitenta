from radar.agent import cycle_outcome, fingerprint, observe
from radar.store import Store
from radar.tinvest import BondEvent


def test_observe_memory():
    assert observe(None, "a") == "baseline"
    assert observe("a", "a") == "nothing_new"
    assert observe("a", "b") == "new"


def test_cycle_outcome_priority():
    assert cycle_outcome(["nothing_new", "nothing_new"]) == "nothing_new"
    assert cycle_outcome(["nothing_new", "baseline"]) == "baseline"
    assert cycle_outcome(["baseline", "new"]) == "new"


def test_store_signal_and_comment(tmp_path):
    db = Store(tmp_path / "radar.db")
    run_id = db.start_run()
    fp = fingerprint(BondEvent("id", "EVENT_TYPE_CPN", "E", "2026-01-01", "", "", "", "info", {}))
    db.upsert_seen("id", "ОФЗ", fp, "quiet")
    db.add_check(run_id, "id", "ОФЗ", fp, "baseline", "quiet")
    db.add_signal(run_id, "id", "ОФЗ", "info", "none", "Нового нет", "baseline", fp)
    db.finish_run(run_id, "baseline", 0, 0, 1, "")
    row = db.add_comment("OFZ:none", "Вы", "проверил дату")
    assert row["body"] == "проверил дату"
    assert db.comments("OFZ:none")[0]["author"] == "Вы"
    again = db.get_seen("id")
    assert again["fingerprint"] == fp
    assert db.last_run()["outcome"] == "baseline"
    assert db.counts()["comments"] == 1
    db.close()
