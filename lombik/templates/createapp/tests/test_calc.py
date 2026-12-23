from decimal import Decimal

import pytest

from application.calc import (add_tax, average, clamp, cumulative, median, moving_average, percent_change,
                              remove_tax, round_money, safe_div, scale, share, split_evenly, weighted_average)


def test_money():
    assert round_money(2.675) == Decimal("2.68") and round_money("2.665") == Decimal("2.67")
    assert add_tax(100, 0.21) == Decimal("121.00") and remove_tax(121, 0.21) == Decimal("100.00")
    parts = split_evenly(100, 3)
    assert parts == [Decimal("33.34"), Decimal("33.33"), Decimal("33.33")] and sum(parts) == Decimal("100.00")
    assert sum(split_evenly(Decimal("10.01"), 7)) == Decimal("10.01")
    with pytest.raises(ValueError):
        split_evenly(10, 0)


def test_percentages():
    assert share(25, 200) == 0.125 and share(1, 0) == 0.0
    assert percent_change(80, 100) == 0.25 and percent_change(100, 80) == -0.2 and percent_change(0, 5) is None
    assert safe_div(10, 0) == 0 and safe_div(10, 4) == 2.5 and safe_div(None, 2, "-") == "-"


def test_lists():
    assert average([4, None, 6]) == 5.0 and average([]) is None
    assert median([3, 1, 2]) == 2 and median([1, 2, 3, 4]) == 2.5 and median([None]) is None
    assert weighted_average([90, 70], [3, 1]) == 85.0
    assert clamp(120, 0, 100) == 100 and clamp(-5, 0, 100) == 0
    assert scale([10, 20, 30]) == [0.0, 0.5, 1.0] and scale([5, 5]) == [0.5, 0.5]
    assert scale([0, None, 10], 0, 100) == [0, None, 100]


def test_chart_data():
    data = {"Mon": 2, "Tue": 4, "Wed": 6}
    assert moving_average(data, 2) == {"Mon": 2.0, "Tue": 3.0, "Wed": 5.0}
    assert cumulative(data) == {"Mon": 2, "Tue": 6, "Wed": 12}
    assert cumulative([1, None, 2]) == [1, 1, 3]
