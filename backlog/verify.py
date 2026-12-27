"""Recheck dateutil issues #1156, #1191, #1236 and #1318 with fixed inputs."""

import argparse
import calendar
import json
from collections import Counter, defaultdict
from datetime import date, datetime, timedelta
from itertools import product
from pathlib import Path

import dateutil
from dateutil.parser import isoparse, parse
from dateutil.relativedelta import relativedelta

from workarounds import english_date, scale_duration, week_date


def attempt(fn, *args, **kwargs):
    """Represent rejected date labels with None. Unexpected errors propagate."""
    try:
        return fn(*args, **kwargs)
    except ValueError:
        return None


def require_equal(actual, expected, case):
    if actual != expected:
        raise AssertionError(f"{case!r} gave {actual!r}, expected {expected!r}")


def classify(counts, expected, actual):
    if expected is None:
        key = "invalid_rejected" if actual is None else "invalid_accepted"
    elif actual is None:
        key = "valid_rejected"
    else:
        key = "valid_correct" if actual == expected else "valid_wrong"
    counts[key] += 1


def iso_weeks(details):
    counts = defaultdict(Counter)
    for year in range(2000, 2400):
        # Week 1 contains January 4. A week belongs to its Thursday's year.
        fourth = date(year, 1, 4)
        first_monday = fourth - timedelta(days=fourth.weekday())
        for week in range(1, 54):
            monday = first_monday + timedelta(weeks=week - 1)
            valid = (monday + timedelta(days=3)).year == year
            for day in range(1, 8):
                text = f"{year}-W{week:02d}-{day}"
                expected = monday + timedelta(days=day - 1) if valid else None
                actual = attempt(isoparse, text)
                group = "week_53" if week == 53 else "weeks_01_to_52"
                classify(counts[group], expected, actual.date() if actual else None)
                if not valid and actual and actual.isocalendar() == (year + 1, 1, day):
                    details["invalid_week_maps_to_next_year_week_01"] += 1
                require_equal(attempt(week_date, text), expected, text)
    return counts


def calendar_dates(details):
    counts = defaultdict(Counter)
    names = ("January February March April may June July August September "
             "October November December").split()
    years = [2000, *range(2015, 2025), 2100]
    defaults = (datetime(2016, 2, 1), datetime(2017, 2, 1))
    for year, month in product(years, range(1, 13)):
        length = calendar.monthrange(year, month)[1]
        for day in range(1, 32):
            expected = datetime(year, month, day) if day <= length else None
            labels = [str(day), f"0{day}"] if day < 10 else [str(day)]
            for label, gap, space, base in product(labels, ("", " "), ("", " "), defaults):
                text = f"{names[month - 1]}{gap}{label},{space}{year}"
                actual = attempt(parse, text, default=base)
                group = "space_after_comma" if space else f"tight_{len(label)}_digit_day"
                classify(counts[group], expected, actual)
                if actual and actual != expected and (
                    actual.year, actual.month, actual.day
                ) == (base.year, month, day):
                    key = "valid_wrong" if expected else "invalid_accepted"
                    details[key + "_with_default_year"] += 1
                if expected and not actual and (month, day) == (2, 29):
                    details["valid_leap_day_rejected"] += 1
                require_equal(attempt(english_date, text), expected, text)
    return counts


def durations():
    counts = defaultdict(Counter)
    start = datetime(2024, 2, 29, 12)
    seconds = {"days": 86400, "hours": 3600, "minutes": 60, "seconds": 1}
    for unit, n, factor in product(seconds, range(-80, 81), range(-5, 6)):
        value = n / 8  # Exact in binary and representable in whole microseconds.
        expected = start + timedelta(microseconds=n * seconds[unit] * 125000 * factor)
        delta = relativedelta(**{unit: value})
        actual = start + delta * factor
        if factor == 1:
            require_equal(start + delta, expected, (unit, value, "unscaled"))
        group = "multiply_by_one" if factor == 1 else "other_factors"
        counts[group]["correct" if actual == expected else "wrong"] += 1
        require_equal(start + scale_duration(unit, value, factor), expected,
                      (unit, value, factor))
    return counts


def examples():
    for text, year in (("may15,2021", 2017), ("may15, 2021", 2017),
                       ("February 29,2016", 2017), ("February 29,2100", 2016)):
        result = attempt(parse, text, default=datetime(year, 2, 1))
        print(f"{text!r} (default year {year}) -> {result} | {attempt(english_date, text)}")
    text = "2021-W53-1"
    print(f"{text!r} -> {attempt(isoparse, text)} | {attempt(week_date, text)}")
    delta = relativedelta(days=1.5)
    print(f"1.5 days * 1 -> {delta * 1} | {scale_duration('days', 1.5, 1)}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--examples", action="store_true", help="show raw and adapted outcomes")
    mode.add_argument("--check", action="store_true", help="compare with the saved results")
    args = parser.parse_args()
    if args.examples:
        examples()
        return

    details = Counter()
    results = {"iso_weeks": iso_weeks(details), "calendar_dates": calendar_dates(details),
               "durations": durations()}
    total = sum(sum(c.values()) for suite in results.values() for c in suite.values())
    results["cases"] = total
    results["details"] = details
    results["adapter_checks_passed"] = total
    if args.check:
        saved = json.loads(Path(__file__).with_name("results.json").read_text("utf-8"))
        require_equal(results, saved, dateutil.__version__)
        print(f"dateutil {dateutil.__version__} matched the snapshot for {total:,} cases")
    else:
        print(json.dumps(results, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
