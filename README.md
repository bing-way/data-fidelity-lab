# Data Fidelity Lab

[中文说明](README.zh-CN.md) · [ZIP filenames](zip/) · [CSV streams](csv/)

Two ways to lose information while still getting a successful conversion. All fixtures are generated locally. There are no real customer records, private archives or bundled application builds.

| What to check | Reproducer | Observed on the pinned Windows runs |
|---|---|---|
| Does a ZIP member keep its name in Markdown? | [One file and a CP932 hint](zip/repro.py) | The heading for `表.txt` became `Х/.txt`. The document body survived. |
| Does a CSV field survive a stream boundary? | [Seven Node regression tests](csv/regression.test.cjs) | A 100,000-row import returned every row, but 18 rows contained different text at a 64 KiB read size. |

## Start small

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

AI-assisted development and local verification. Original work is available under the [MIT license](LICENSE). The ZIP patch includes context from MarkItDown under its [upstream license](zip/LICENSE.markitdown).
