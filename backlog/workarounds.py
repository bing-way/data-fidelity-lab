"""Small input-specific adapters. These functions never patch dateutil."""

import re
from datetime import date, datetime

from dateutil.relativedelta import relativedelta


_MONTHS = (
    "january february march april may june july august september october "
    "november december"
).split()


def english_date(text: str) -> datetime:
    """Read a full English month name, day, comma and four-digit year."""
    match = re.fullmatch(r"([A-Za-z]+) ?([0-9]{1,2}), ?([0-9]{4})", text)
    if not match:
        raise ValueError("expected an English month, day and comma-separated year")
    name, day, year = match.groups()
    return datetime(int(year), _MONTHS.index(name.lower()) + 1, int(day))


def week_date(text: str) -> date:
    """Read an extended ISO week date and validate the week in its ISO year."""
    match = re.fullmatch(r"([0-9]{4})-W([0-9]{2})-([0-9])", text)
    if not match:
        raise ValueError("expected YYYY-Www-D")
    return date.fromisocalendar(*map(int, match.groups()))


def scale_duration(unit: str, value: float, factor: int) -> relativedelta:
    """Scale one fixed-duration component by an integer, at microsecond precision."""
    if unit not in ("days", "hours", "minutes", "seconds"):
        raise ValueError("expected days, hours, minutes or seconds")
    if type(factor) is not int:
        raise TypeError("expected an integer factor")
    return relativedelta(**{unit: value}).normalized() * factor
