"""Блок H / R4: три раздельных счётчика, без слитого «n». """
from radar.audience import audience_metrics, counters


def test_three_separate_blocks():
    m = audience_metrics()
    assert set(["custdev_live", "custdev_public", "pilot"]).issubset(m)
    assert "custdev" not in m  # слитое «n=7» запрещено


def test_counter_shapes_are_independent():
    c = counters()
    assert c["custdev_live"]["n"] == 4
    assert c["custdev_public"]["n"] == 23
    assert c["custdev_public"]["loss_cases_n"] == 3
    assert c["pilot"]["n"] == 5
    assert c["pilot"]["need_n"] == 8
    # публичные кейсы явно НЕ интервью
    assert "НЕ интервью" in c["custdev_public"]["label"]
