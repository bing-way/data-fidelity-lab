# Four long-standing dateutil reports, tested on two releases

A one-character change can send a record to a different year. With a fixed
default of 2017-02-01, parsing `may5,2021` yields 2021-05-05. Padding the day
to `may05,2021` yields **2017-05-05**. A similar effect can turn an impossible
date into a valid one.

We reproduced four reports that were open when checked, on CPython 3.12.14
with **python-dateutil 2.9.0.post0 and 4.0.0**. Each release gave the same
aggregate results over 201,564 cases, with 23,353 differences from the
expectations below. The samples deliberately stress the reported cases.
These counts cannot estimate failure rates in real imports.

| Upstream report | Minimal case | Observed on both releases | Expected here |
| --- | --- | --- | --- |
| [#1191, February 2022](https://github.com/dateutil/dateutil/issues/1191) | `may15,2021`, default year 2017 | 2017-05-15 | 2021-05-15 |
| [#1156, July 2021](https://github.com/dateutil/dateutil/issues/1156) | `February 29,2016`, default year 2017 | Rejected | 2016-02-29 |
| [#1236, October 2022](https://github.com/dateutil/dateutil/issues/1236) | `2021-W53-1` | 2022-01-03 | Reject a week outside its ISO year |
| [#1318, November 2023](https://github.com/dateutil/dateutil/issues/1318) | `relativedelta(days=1.5) * 1` | 24 hours | 36 hours |

## Reproduce

From this directory, use a fresh Python 3.12 virtual environment per release.
For 2.9.0.post0, substitute `requirements-legacy.txt` in the first command.

```sh
python -m pip install -r requirements.txt
python verify.py --examples
python verify.py --check
```

Examples show the library result on the left and the local adapter on the
right. `None` denotes a caught `ValueError`. Run `python verify.py` for the
full JSON report. Both full modes test each adapter against the reference
case by case. `--check` also compares the aggregate counts with
[results.json](results.json). A changed count warrants review, including
when a future release fixes an issue. The runner uses fixed inputs and
requires no network access after installation.

## What the tests distinguish

### Calendar dates with a comma

The two parser reports share one 46,080-case matrix. It covers every month,
days 1 through 31, both spellings of single-digit days, optional spaces after
the month and comma, and explicit default dates of February 1 in 2016 and
2017. Input years are 2000, 2015 through 2024 and 2100. Calendar month lengths
determine validity. The expected date uses the literal year, month and day.

| Spacing and day width | Cases | Wrong date | Valid rejected | Invalid accepted |
| --- | ---: | ---: | ---: | ---: |
| Space after comma | 23,040 | 0 | 0 | 0 |
| No space after comma, one digit | 5,184 | 0 | 0 | 0 |
| No space after comma, two digits | 17,856 | 16,066 | 8 | 16 |

Every wrong date preserved month and day but used the default year. All
eight rejected valid dates were February 29. In the other direction,
`February 29,2100` became **2016-02-29** with the leap-year default.
This is especially easy to miss if tests only use dates from the default year.
The general [parser](https://dateutil.readthedocs.io/en/stable/parser.html)
is permissive. For a known column format, [english_date](workarounds.py)
reads the fields explicitly. It accepts full English month names, ASCII
digits and the optional spaces above. Applying a global comma replacement
could also affect decimal fractions in unrelated fields.

### ISO week dates

The sweep covers ISO years 2000–2399, weeks 01–53 and weekdays 1–7.
The reference finds the Monday of the week containing January 4 and checks
which year contains each week's Thursday. This follows the
[ISO calendar rule in the Python documentation](https://docs.python.org/3.12/library/datetime.html#datetime.date.isocalendar).

All 146,097 valid labels were correct, including 497 dates in real week 53s.
All 2,303 invalid labels mapped to week 01 of the next ISO year, preserving
the weekday. That can merge distinct input keys. For example, `2021-W53-1`
collides with `2022-W01-1`. The
[isoparse documentation](https://dateutil.readthedocs.io/en/stable/parser.html#dateutil.parser.isoparse)
cautions that rejection behavior may change. For strict `YYYY-Www-D` fields,
[week_date](workarounds.py) validates with
[date.fromisocalendar](https://docs.python.org/3.12/library/datetime.html#datetime.date.fromisocalendar).

### Fractional durations

We scaled one component at a time (days, hours, minutes or seconds) from
−10 through +10 in steps of 1/8, by integer factors from −5 through +5.
We compared the resulting timestamp against integer microsecond arithmetic
at 2024-02-29 12:00. All 644 unscaled inputs were correct. Multiplication
by one changed 560 of them. Overall, 4,960 of the 7,084 products differed.

[scale_duration](workarounds.py) calls
[normalized()](https://dateutil.readthedocs.io/en/stable/relativedelta.html#dateutil.relativedelta.relativedelta.normalized)
before multiplying. The tests cover exact eighths, whole microseconds and
naive datetimes. They do not establish behavior for calendar months,
fractional factors, sub-microsecond rounding, or time-zone transitions.
All three adapters passed every case in their respective matrices on both
releases. They are local options for these input formats and leave the
installed library untouched.

We also tested a [source-level candidate for #1318](duration/) against
the release's 92 tests for `relativedelta`. It preserved integer scaling in
both operand orders across the tested fractional inputs. The candidate
leaves multiplication by 1.0 and division by 1 unchanged, so both can
still truncate. The [local checks](duration/checks.py) make this limit explicit.
