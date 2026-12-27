"""Seven local occurrences in New York, five distinct UTC instants on dateutil 4.0.0."""
from datetime import datetime, timezone
from importlib.resources import files
from itertools import islice
from zoneinfo import ZoneInfo

from dateutil.rrule import MINUTELY, rrule
from dateutil.tz import datetime_exists

with files("tzdata.zoneinfo").joinpath("America", "New_York").open("rb") as source:
    zone = ZoneInfo.from_file(source, key="America/New_York")

start = datetime(2038, 3, 14, 1, 15, tzinfo=zone)


def slots(count):
    return rrule(MINUTELY, interval=30, dtstart=start, count=count)


# This policy is for a wall-clock schedule that requires seven real slots.
# Requesting seven first and then filtering can silently shorten the schedule.
raw = list(slots(7))
filtered = list(islice((t for t in slots(12) if datetime_exists(t)), 7))
for name, schedule in [("raw", raw), ("skip gaps before counting", filtered)]:
    print(name)
    utc = [t.astimezone(timezone.utc) for t in schedule]
    for label, instant in zip(schedule, utc):
        print(label.isoformat(), "=>", instant.isoformat(), "exists:", datetime_exists(label))
    print(len(set(utc)), "unique UTC instants")
    if name != "raw" and (len(utc) != 7 or any(a >= b for a, b in zip(utc, utc[1:]))):
        raise RuntimeError("Expected seven distinct, increasing instants")
