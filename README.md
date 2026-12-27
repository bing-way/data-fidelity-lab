# Data Fidelity Lab

[中文说明](README.zh-CN.md) · [Reproduction guides](#six-more-experiments) · [ZIP filenames](zip/) · [CSV streams](csv/)

Can you still trust a record after it has been parsed, converted or restored? We compare individual fields, timestamps and file contents against known inputs. The historical studies work backwards from published tables. The software experiments use generated inputs and contain no customer records, private archives or bundled application builds.

## Six more experiments

Each link opens a short example, an explanation of what was measured and commands to rerun it.

| Study | What we found | What helped |
|---|---|---|
| [Restoring backups on Windows](backups/) | Across 30 restores, all paths survived. Of 300,000 file versions, 2,700 differed in content. All were on the same 100 paths edited without changing size or modification time. | Forced reads or hashing restored all 100 edits in a separate paired test with restic, Kopia and rustic. |
| [Tables for AI document pipelines](documents/) | Four extractors retained every number across 512 pages. A reader following text order assigned 1,532 values to the wrong station or month on MarkItDown output. | pypdf layout mode and a coordinate-aware control recovered all 15,360 assignments here. |
| [Two Papa Parse preview fixes](preview/) | Across 10,368 string configurations, #1240 fixed missed completions but left 331 row mismatches. A historical alternative missed writable completion in 88 duplex probes. | [Combining the counting rule with #1240](preview/step-count.patch) passed both matrices. |
| [Four open dateutil reports](backlog/) | Both tested releases differed from our expectations on 23,353 of 201,564 targeted cases. A padded day could replace the supplied year with the default. | [Three small adapters](backlog/workarounds.py) and a [candidate for integer scaling](backlog/duration/) passed their respective tests. |
| [100 years of clock changes](time/) | With pinned rules, seven half-hour slots can represent five distinct instants. 500 targeted forward transitions repeated at least one UTC time. | Skipping nonexistent times before counting matched the UTC reference on all 1,000 schedules. |
| [Recomputing three astronomy papers](research/) | Hubble's 1929 group result rounds to 530. We recovered a later preprint's median of 72 but could not reproduce a symmetric ±3 from its printed table. | [Six input tables and the analysis](research/reproduce.py) separate rounding and model choices from missing data. |

## Original conversion tests

| What to check | Reproducer | Observed on the pinned Windows runs |
|---|---|---|
| Does a ZIP member keep its name in Markdown? | [One file and a CP932 hint](zip/repro.py) | The heading for `表.txt` became `Х/.txt`. The document body survived. |
| Does a CSV field survive a stream boundary? | [Seven Node regression tests](csv/regression.test.cjs) | A 100,000-row import returned every row, but 18 rows contained different text at a 64 KiB read size. |

## Start small

For an offline check of the six studies, run `python -B check.py` from the repository root with Python 3.11+. It reconciles the recorded breakdowns, runs the document scoring tests and recomputes the astronomy results. To repeat the measurements with the actual parsers, date libraries and backup tools, follow the individual study guides.

From the repository root, Python 3.11+ can check all generated ZIP entries against the standard library without installing anything.

```sh
python -X utf8 zip/verify.py
```

To test an application, follow the [MarkItDown instructions](zip/README.md) for a specific checkout or run the [Papa Parse probe](csv/README.md) against a trusted local source file.

```sh
node csv/verify.cjs /path/to/papaparse.js
```

## How to read the results

The ZIP test checks file headings separately from body text. The CSV test compares individual fields and records parser diagnostics separately. An input can pass one check while failing another.

These are deliberately selected boundary cases. The counts describe the fixtures, not production failure rates. Each study identifies the source revision and reports limitations. The upstream projects have not endorsed these findings.

AI-assisted development and local verification. Original work is available under the [MIT license](LICENSE). The patches include code from [MarkItDown](zip/LICENSE.markitdown) and [Papa Parse](preview/LICENSE.papaparse) under their respective upstream licenses.
