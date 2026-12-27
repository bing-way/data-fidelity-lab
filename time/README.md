# Seven half-hour labels can represent only five instants

[Reproducer](repro.py) · [Full probe](verify.py) · [Recorded results](results.json)

A local schedule starts in New York at 01:15 on 14 March 2038. It requests seven times 30 minutes apart. With the pinned time-zone rules, clocks skip from 01:59 to 03:00 that day. Python-dateutil 4.0.0 returns seven labels, including two that never occur. Converted to UTC, the sequence **goes backwards once and repeats two instants**.

| Position | New York label | Exists? | UTC | UTC when gaps are skipped before counting |
|---:|---|---|---|---|
| 1 | 01:15 −05:00 | Yes | 06:15 | 06:15 |
| 2 | 01:45 −05:00 | Yes | 06:45 | 06:45 |
| 3 | 02:15 −05:00 | No | 07:15 | 07:15 |
| 4 | 02:45 −05:00 | No | 07:45 | 07:45 |
| 5 | 03:15 −04:00 | Yes | **07:15** | 08:15 |
| 6 | 03:45 −04:00 | Yes | **07:45** | 08:45 |
| 7 | 04:15 −04:00 | Yes | 08:15 | 09:15 |

In the last column, position 3 is the real 03:15 slot, not the imaginary 02:15 label. Simply dropping nonexistent labels **after** requesting seven leaves only five. This is a concrete consequence of [dateutil issue #1425](https://github.com/dateutil/dateutil/issues/1425). No jobs were scheduled or executed.

## Reproduce

From this directory, use a fresh Python 3.12 environment. The reference run used CPython 3.12.14 on Windows, python-dateutil 4.0.0 and tzdata 2026.6 (IANA 2026f). No clock settings are changed. The tests run offline after installation.

```sh
python -m pip install -r requirements.txt
python repro.py
python verify.py --check
```

Use `python verify.py` to measure a different installation. The JSON goes to stdout. `--check` compares all measurements and dependency versions to the recorded file, allowing a different Python version or platform. A match reproduces the discrepancies too.

## A century of offset changes

From 2027-01-01 through 2126-12-31 UTC the probe found these changes in eight zones. Each change gets one deliberately targeted seven-slot schedule, starting 45 minutes before the first missing or repeated wall label. These are stress cases. They do not estimate how often users encounter a problem.

| Change | Rules tested | Repeated UTC | UTC goes backwards | Fewer than seven after filtering | Differences if filtered first |
|---|---:|---:|---:|---:|---:|
| Forward, 60 minutes | 400 | 400 | 400 | 400 | 0 |
| Forward, 30 minutes | 100 | 100 | 0 | 100 | 0 |
| Backward, 30 or 60 minutes | 500 | 0 | 0 | 0 | 0 |

- The forward and backward cases came from New York, Santiago, Berlin, Lord Howe and Chatham. Casablanca, Kathmandu and Shanghai yielded no detected changes in this run. Empty transition groups in the JSON mean no sampled offset changes.
- The scanner checks UTC offsets six hours apart and bisects each detected change to one second. Multiple changes that cancel within one window could escape detection. The sample covers half-hour and one-hour transitions only.
- The comparison policy is **skip nonexistent wall times, take the earlier occurrence of an ambiguous label, stop at seven real slots**. The reference enumerates UTC instants on a 15-minute grid around each detected change, maps to local labels and keeps the first instance of each label. It then selects the requested half-hour labels. The library and reference share the same zone data, but the reference never calls the recurrence engine.
- The filtered version uses [`datetime_exists`](https://dateutil.readthedocs.io/en/stable/tz.html#dateutil.tz.datetime_exists) before taking seven values. The 12-candidate bound in this fixture is sufficient for a single gap of at most one hour. A production scheduler needs its own bound and policy. For a fixed elapsed duration, stepping in UTC is a different contract, especially during a backward change.

The [dateutil documentation](https://dateutil.readthedocs.io/en/stable/rrule.html) describes skipping invalid recurrence instances. [RFC 5545 §3.3.10](https://www.rfc-editor.org/rfc/rfc5545.html#section-3.3.10) contains both a skip rule and a later reference to [§3.3.5](https://www.rfc-editor.org/rfc/rfc5545.html#section-3.3.5) for interpreting a computed local start in a gap or fold. The latter uses the pre-gap offset for an explicit nonexistent local time. The table reports behavior and a stated application policy, without assuming that every scheduler must make the same choice.

## Three separate controls

| Control | Coverage | Observed differences |
|---|---:|---:|
| Signed 32-bit epoch boundary | 172,801 consecutive seconds | 0 |
| Month-end recurrence | 49,491 rules, 395,928 returned dates | 0 |
| UTC-midnight offset comparison | 292,192 zone and date pairs | 0 |

**2038.** Compare [`datetime.fromtimestamp`](https://docs.python.org/3.12/library/datetime.html#datetime.datetime.fromtimestamp), its timestamp round trip and dateutil's ISO parser against UTC epoch arithmetic for every second within 86,400 seconds of `2**31`, inclusive. The first second above signed 32-bit capacity is 2038-01-19 03:14:08 UTC. This checks the installed runtime. It says nothing about other operating systems, database columns or devices using 32-bit storage.

**2100 and month ends.** For all valid start days 28–31 in years 2000–2399, compare eight monthly occurrences at intervals of 1, 3 and 12 months against independent integer month arithmetic and the [Gregorian leap rule](https://www.rfc-editor.org/rfc/rfc3339.html#appendix-C). The reference skips 39,963 invalid candidates. A 12-month rule starting on 2096-02-29 next fires on 2104-02-29. The start range covers a full Gregorian cycle, and some sequences finish after 2399.

**Zone readers.** Compare [`ZoneInfo.from_file`](https://docs.python.org/3.12/library/zoneinfo.html#zoneinfo.ZoneInfo.from_file) and dateutil's `tzfile` at every UTC midnight using the very same [tzdata](https://pypi.org/project/tzdata/2026.6/) files, bypassing the host zone database. Agreement is a cross-check of the readers, not independent confirmation of future policy. All future transitions are conditional on these pinned rules and may change with new legislation or data releases.
