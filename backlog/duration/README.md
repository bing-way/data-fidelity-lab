# Preserving fractional durations in dateutil #1318

With python-dateutil 4.0.0, `relativedelta(days=1.5) * 1` changes a
36-hour shift to 24 hours. This [local patch](integer-scale.patch)
preserves the fraction for a built-in integer multiplier in both operand
orders. It targets [the reported operation](https://github.com/dateutil/dateutil/issues/1318).
It has not been submitted upstream.

## Results

CPython 3.12.14 on Windows, pytest 8.4.2. We ran the original release's
`tests/test_relativedelta.py` before and after applying the patch to a
temporary copy. The patched run also executes [seven local checks](checks.py).

| Check | Release | Candidate |
| --- | ---: | ---: |
| Upstream tests passed | 92/92 | 92/92 |
| Wrong timestamps, delta × integer | 4,960/7,084 | 0/7,084 |
| Wrong timestamps, integer × delta | 4,960/7,084 | 0/7,084 |

Each direction covers the same 7,084 cases. The reference adds an exact
integer number of microseconds to 2024-02-29 12:00. Each input has one
component from days, hours, minutes or seconds, with values from −10 to +10
in eighths and multipliers from −5 to +5. All 99 tests in the combined run
passed.

For 165 combinations of integer components and factors, the original and
patched objects had identical field values and types. We also compared
their effects at three calendar boundaries, including January 31 and
February 29. A separate mixed case with fractional days, relative years
and months, absolute fields, a leap-day adjustment and a weekday selector
checks that only the intended day component changes.

## Reproduce

Use a fresh Python 3.12 virtual environment from this directory. The middle
command downloads the [source archive from PyPI](https://pypi.org/project/python-dateutil/4.0.0/#files).
Skip it if you already have the archive.

```sh
python -m pip install pytest==8.4.2
python -c "from urllib.request import urlretrieve; urlretrieve('https://files.pythonhosted.org/packages/18/39/b3927f3616f6223832f9b760e4208e8a7c7e1dea2b4d9ad7d32a5d214c3a/python_dateutil-4.0.0.tar.gz', 'python_dateutil-4.0.0.tar.gz')"
python -B check.py python_dateutil-4.0.0.tar.gz
```

[check.py](check.py) checks the archive against the SHA-256 published by
PyPI before loading code. It stages the relevant source and test files in
a temporary directory, checks the patched source hash, and removes that
directory after both runs. It works offline once pytest and the archive
are available. No installed dateutil package is required or modified.

## Scope and trade-offs

- The patch preserves nonintegral products of built-in float components
  and built-in integer factors for days through seconds. The constructor
  converts weeks into days before multiplication. Integral products still
  use the original integer conversion. Year, month and microsecond scaling
  keep their existing code.
- The candidate retains fractional fields where possible. For example,
  multiplying 1.5 days by 1 still gives 1.5 days. Keeping the field in days
  also preserves the unscaled return type when adding to a plain `date`.
  Use a `datetime` when the time of day matters.
- **An unresolved API choice** is whether `1.0` should behave like `1`.
  This narrow candidate leaves `delta * 1.0` and `delta / 1` subject to
  the original truncation. The division operator calls multiplication with
  a float reciprocal. Extending the patch to floats would change division
  too. This distinction needs review before adoption.
- Tests cover exact eighths at ordinary magnitudes. They do not settle
  arbitrary float rounding, sub-microsecond precision, nonstandard numeric
  types, time-zone arithmetic or performance. For a caller-side option
  limited to fixed durations and integer factors, see
  [scale_duration](../workarounds.py).

## Source and license

The patch modifies `src/dateutil/relativedelta.py` in the official
[python-dateutil 4.0.0 source distribution](https://pypi.org/project/python-dateutil/4.0.0/#files).
The patch context and removed lines come from that release.
[LICENSE.dateutil](LICENSE.dateutil) reproduces the upstream license file.
The upstream test file runs directly from the verified distribution.
