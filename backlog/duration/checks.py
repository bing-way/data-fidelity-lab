"""Focused pytest cases. check.py stages the two implementations side by side."""

from datetime import date, datetime, timedelta
from itertools import product
from pathlib import Path

import pytest

import dateutil.relativedelta as module
from dateutil._baseline import relativedelta as original
from dateutil.relativedelta import FR, relativedelta as candidate

START = datetime(2024, 2, 29, 12)
UNITS = {"days": 86400, "hours": 3600, "minutes": 60, "seconds": 1}


def fields(delta):
    # Cross-module class equality would fail. Compare field names, values and types.
    return {name: (type(value), value) for name, value in vars(delta).items()}


def test_report_and_plain_date():
    assert Path(module.__file__).parent == Path(__file__).parent / "dateutil"
    assert START + original(days=1.5) * 1 == START + timedelta(days=1)
    delta = candidate(days=1.5)
    assert delta * 1 == 1 * delta == delta
    assert START + delta * 1 == START + timedelta(hours=36)
    for days in (1.5, -1.5):
        # Preserve the original *unscaled* date semantics, including return type.
        assert START.date() + candidate(days=days) * 1 == START.date() + original(days=days)
        assert type(START.date() + candidate(days=days) * 1) is date


@pytest.mark.parametrize("left", [False, True])
def test_exact_eighths(left):
    wrong_before = 0
    for unit, n, factor in product(UNITS, range(-80, 81), range(-5, 6)):
        kwargs = {unit: n / 8}
        expected = START + timedelta(microseconds=n * UNITS[unit] * 125000 * factor)
        before, after = original(**kwargs), candidate(**kwargs)
        old = factor * before if left else before * factor
        new = factor * after if left else after * factor
        wrong_before += (START + old != expected)
        assert START + new == expected, (unit, n, factor, left)
    assert wrong_before == 4960


def test_calendar_and_absolute_fields():
    # No input fractions. Compare field types as well as dates at month boundaries.
    anchors = [datetime(2023, 1, 31), START, datetime(2100, 3, 1)]
    for years, months, factor in product((-2, 0, 1), (-13, -1, 0, 2, 11), range(-5, 6)):
        kwargs = dict(years=years, months=months, days=-2, hours=14, minutes=45,
                      seconds=42, microseconds=740000, leapdays=1,
                      day=31, weekday=FR(-1), minute=14)
        before = original(**kwargs) * factor
        after = candidate(**kwargs) * factor
        assert fields(after) == fields(before)
        for base in anchors:
            assert base + after == base + before


def test_mixed_delta_preserves_calendar_fields():
    kwargs = dict(years=1, months=11, days=1.5, year=2024, month=2, day=29,
                  hour=7, minute=10, second=20, microsecond=50,
                  leapdays=-1, weekday=FR(1))
    for factor in (-3, -1, 1, 2, 3):
        before, after = original(**kwargs) * factor, candidate(**kwargs) * factor
        old, new = fields(before), fields(after)
        del old["days"], new["days"]
        assert old == new
        assert after.days == 1.5 * factor
        before.days = 1.5 * factor
        assert START + after == START + before


def test_carries_weeks_and_subclasses():
    class Child(candidate):
        pass

    delta = Child(weeks=0.5, days=-0.125, hours=-20.75, minutes=42.25, seconds=-59.5)
    duration = timedelta(days=3, hours=9) + timedelta(hours=-20.75, minutes=42.25,
                                                       seconds=-59.5)
    for factor in (-7, -1, 0, 1, 9):
        scaled = delta * factor
        assert type(scaled) is Child
        assert START + scaled == START + duration * factor


def test_out_of_scope_operations():
    for kwargs in [dict(days=1.5), dict(months=7, hours=1.25), dict(microseconds=2.5)]:
        before, after = original(**kwargs), candidate(**kwargs)
        for factor in (1.0, -0.5, 2.5, True, "2"):
            assert fields(after * factor) == fields(before * factor)
        for divisor in (1, 2, -0.5):
            assert fields(after / divisor) == fields(before / divisor)
    assert fields(candidate(microseconds=2.5) * 1) == fields(original(microseconds=2.5) * 1)
    for key in ("months", "years"):
        with pytest.raises(ValueError):
            candidate(**{key: 1.5})
