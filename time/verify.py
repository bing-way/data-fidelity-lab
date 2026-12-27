"""Check epoch seconds, month-end recurrence and wall schedules under pinned TZif data."""
import argparse
import json
import platform
from collections import Counter
from datetime import datetime, timedelta, timezone
from importlib.resources import files
from itertools import islice
from pathlib import Path
from zoneinfo import ZoneInfo

import dateutil
import tzdata
from dateutil.parser import isoparse
from dateutil.rrule import MINUTELY, MONTHLY, rrule
from dateutil.tz import datetime_exists, tzfile

UTC = timezone.utc
MINUTE = timedelta(minutes=1)
SECOND = timedelta(seconds=1)
START = datetime(2027, 1, 1, tzinfo=UTC)
STOP = datetime(2127, 1, 1, tzinfo=UTC)
ZONES = (
    "America/New_York", "America/Santiago", "Europe/Berlin", "Africa/Casablanca",
    "Australia/Lord_Howe", "Pacific/Chatham", "Asia/Kathmandu", "Asia/Shanghai",
)


def epoch_probe():
    """Compare platform conversions to a UTC epoch plus integer timedeltas."""
    epoch = datetime(1970, 1, 1, tzinfo=UTC)
    pivot = 2**31
    mismatch = 0
    first = None
    for sec in range(pivot - 86400, pivot + 86401):
        expected = epoch + sec * SECOND
        try:
            got = datetime.fromtimestamp(sec, tz=UTC)
            parsed = isoparse(expected.strftime("%Y-%m-%dT%H:%M:%SZ"))
            if got == parsed == expected and got.timestamp() == sec:
                continue
            detail = [got.isoformat(), parsed.isoformat(), got.timestamp()]
        except (OverflowError, OSError, ValueError) as error:
            detail = type(error).__name__
        mismatch += 1
        first = first or {"second": sec, "expected": expected.isoformat(), "got": detail}
    return {"seconds": 172801, "first_outside_int32": (epoch + pivot * SECOND).isoformat(),
            "mismatches": mismatch, "first_difference": first}


def days_in_month(y, m):
    leap = y % 4 == 0 and (y % 100 != 0 or y % 400 == 0)
    return (31, 28 + int(leap), 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)[m - 1]


def month_probe():
    """Test every valid start day 28..31 in a full 400-year cycle."""
    mismatch = plans = skips = 0
    first = None
    for month in range(2000 * 12, 2400 * 12):
        year, m = divmod(month, 12)
        for day in range(28, days_in_month(year, m + 1) + 1):
            start = datetime(year, m + 1, day, 9)
            for step in (1, 3, 12):
                plans += 1
                want = []
                pos = month
                while len(want) < 8:
                    y, k = divmod(pos, 12)
                    if day <= days_in_month(y, k + 1):
                        want.append((y, k + 1, day, 9, 0, 0))
                    else:
                        skips += 1
                    pos += step
                got = [t.timetuple()[:6] for t in rrule(
                    MONTHLY, interval=step, dtstart=start, count=8
                )]
                if want != got:
                    mismatch += 1
                    first = first or {"start": start.isoformat(), "step": step,
                                      "want": want, "got": got}
    leap_example = list(rrule(MONTHLY, interval=12, dtstart=datetime(2096, 2, 29), count=2))
    return {"rules": plans, "dates": 8 * plans, "invalid_candidates_skipped_by_reference": skips,
            "mismatched_rules": mismatch, "first_difference": first,
            "leap_day_example": [str(t.date()) for t in leap_example]}


def transition_instant(zone, left, right, initial):
    while right - left > SECOND:
        mid = left + ((right - left) // SECOND // 2) * SECOND
        if mid.astimezone(zone).utcoffset() == initial:
            left = mid
        else:
            right = mid
    return right


def expected_slots(zone, instant, start):
    """Map real instants into local labels and keep the first instance of each label."""
    by_local = {}
    for i in range(-4 * 60, 7 * 60 + 1, 15):
        t = instant + i * MINUTE
        local = t.astimezone(zone).replace(tzinfo=None)
        by_local.setdefault(local, t)
    slots = [start + 30 * i * MINUTE for i in range(12)]
    expected = [by_local[s] for s in slots if s in by_local][:7]
    if len(expected) != 7 or expected != sorted(set(expected)):
        raise RuntimeError("Reference window cannot resolve this transition")
    return expected


def probe_rule(zone, instant, before, after, counts):
    # First label in the interval that is skipped (gap) or repeated (fold).
    edge = instant.replace(tzinfo=None) + min(before, after)
    if abs(after - before) not in (30 * MINUTE, 60 * MINUTE):
        raise RuntimeError("Inspect unanticipated transition width")
    naive = edge - 45 * MINUTE
    start = naive.replace(tzinfo=zone)
    if not datetime_exists(start):
        raise RuntimeError("The initial time must exist")
    want = expected_slots(zone, instant, naive)
    raw = list(rrule(MINUTELY, dtstart=start, interval=30, count=7))
    # Upper bound for this experiment only. At most two of these labels are skipped.
    more = rrule(MINUTELY, dtstart=start, interval=30, count=12)
    guarded = list(islice((d for d in more if datetime_exists(d)), 7))
    utc = [d.astimezone(UTC) for d in raw]
    real = [t.astimezone(zone).replace(tzinfo=None) == d.replace(tzinfo=None)
            for t, d in zip(utc, raw)]
    counts["rules"] += 1
    counts["nonexistent_labels"] += real.count(False)
    counts["rules_with_repeated_utc"] += len(utc) != len(set(utc))
    counts["rules_with_reverse_step"] += any(a > b for a, b in zip(utc, utc[1:]))
    counts["short_if_filtered_after_count"] += sum(real) < 7
    expected_labels = [t.astimezone(zone).isoformat() for t in want]
    # Compare the wall label *and* its offset. An imaginary datetime can compare
    # equal to a valid one after converting both to UTC.
    counts["raw_mismatches"] += [t.isoformat() for t in raw] != expected_labels
    counts["guarded_mismatches"] += [t.isoformat() for t in guarded] != expected_labels


def zone_probe(key):
    source = files("tzdata.zoneinfo").joinpath(*key.split("/"))
    with source.open("rb") as f:
        zone = ZoneInfo.from_file(f, key=key)
    with source.open("rb") as f:
        other = tzfile(f)
    shifts = {"gap": Counter(), "fold": Counter()}
    stats = Counter()
    first = None
    t = START
    before = t.astimezone(zone).utcoffset()
    while t < STOP:
        next_t = t + 360 * MINUTE
        after = next_t.astimezone(zone).utcoffset()
        if t.hour == 0:
            stats["utc_midnights"] += 1
            one, two = t.astimezone(zone), t.astimezone(other)
            if one.utcoffset() != two.utcoffset():
                stats["offset_disagreements"] += 1
                first = first or [t.isoformat(), one.isoformat(), two.isoformat()]
        if before != after:
            transition = transition_instant(zone, t, next_t, before)
            group = "gap" if before < after else "fold"
            probe_rule(zone, transition, before, after, shifts[group])
        t, before = next_t, after
    return {"utc_midnights": stats["utc_midnights"],
            "offset_disagreements": stats["offset_disagreements"],
            "first_offset_difference": first, **shifts}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify the recorded measurements")
    args = parser.parse_args()
    report = {
        "python": platform.python_version(), "platform": platform.system(),
        "dateutil": dateutil.__version__, "tzdata": tzdata.__version__, "iana": tzdata.IANA_VERSION,
        "epoch": epoch_probe(), "calendar": month_probe(),
        "zones": {key: zone_probe(key) for key in ZONES},
    }
    totals = {"gap": Counter(), "fold": Counter(), "utc_midnights": 0, "offset_disagreements": 0}
    for z in report["zones"].values():
        for key in ("gap", "fold"):
            totals[key].update(z[key])
        for key in ("utc_midnights", "offset_disagreements"):
            totals[key] += z[key]
    report["totals"] = totals
    text = json.dumps(report, indent=2)
    print(text)
    if args.check:
        saved = json.loads(Path(__file__).with_name("results.json").read_text("utf-8"))
        current = json.loads(text)
        for key in ("platform", "python"):
            saved.pop(key)
            current.pop(key)
        if saved != current:
            raise SystemExit("Measurements or dependencies differ from the pinned run")


if __name__ == "__main__":
    main()
