# When every number survives but the table changes

A PDF viewer can paint two pages identically while a text consumer assigns January's shipments to March. This experiment checks what a fixed, order-based downstream reader can recover from four open-source PDF extractors. It also tests a coordinate-aware alternative. There is **no language model call**, OCR or external document service in this benchmark.

## One example

Sheet 01, station K01, shows 兰州 with 960508 in January, 524550 in February and 640151 in March. Two copies of the open table render identically. In the second, the PDF paints the numbers right to left. The default pypdf text stream changes from `960508 524550 640151` to `640151 524550 960508` (whitespace normalized). Switching to pypdf's layout mode restores the expected order for this example.

## Reproduce

The tested environment was Windows x64 with CPython 3.12.14. Use an isolated environment, for example the following commands in PowerShell from this directory. The font comes from the [Google Fonts source tree](https://github.com/google/fonts/tree/a85815a42757630ce188fdad368c2dfc444d4773/ofl/notosanssc) under the SIL Open Font License. Its SHA-256 is checked before use. No font, PDF or input records are downloaded by the test runner.

```powershell
py -3.12 -m venv .venv
$py = (Resolve-Path .venv/Scripts/python.exe).Path
& $py -m pip install -r requirements.txt
Invoke-WebRequest -Uri 'https://raw.githubusercontent.com/google/fonts/a85815a42757630ce188fdad368c2dfc444d4773/ofl/notosanssc/NotoSansSC%5Bwght%5D.ttf' -OutFile NotoSansSC.ttf
& $py -X utf8 test_scoring.py
& $py -X utf8 bench.py --font NotoSansSC.ttf --tables 2 --samples samples
& $py -X utf8 bench.py --font NotoSansSC.ttf --check results.json
```

The small run writes 16 one-page PDFs plus their expected arrays and raw text to a **new** directory. Compare `open-row-zh.json` with `open-alt-zh.json`. Without `--samples`, the generated PDFs stay in memory. The full check compares all counts to [the observed snapshot](results.json), including known differences. Platform and package metadata are recorded separately. Seven small tests exercise the scoring rules without any third-party dependencies.

## Results

All five text modes and the coordinate-aware reader retained all **15,360** expected numeric tokens and all **5,120** city-name occurrences by presence on their own pages. The table below scores the outputs **together with the consumer**. A wrong assignment does not by itself establish a bug in an extractor.

| Extractor and consumer | Correct cells | Wrong row | Same row, wrong month | Unassigned | Exact pages / 512 | Changed text / 256 pairs |
|---|---:|---:|---:|---:|---:|---:|
| MarkItDown Markdown, token order | 12,682 | 766 | 766 | 1,146 | 384 | 0 |
| pypdf default, token order | 10,240 | 0 | 1,280 | 3,840 | 320 | 256 |
| pypdf layout, token order | 15,360 | 0 | 0 | 0 | 512 | 0 |
| pdfplumber text, token order | 13,770 | 666 | 666 | 258 | 432 | 0 |
| PDFium via pypdfium2, token order | 11,520 | 0 | 0 | 3,840 | 384 | 192 |
| pdfplumber words, geometry then token order | 15,360 | 0 | 0 | 0 | 512 | 0 |

MarkItDown and pdfplumber share dependencies. These paired observations over a designed corpus cannot predict performance on real documents. The two pypdf modes use the same version. Changed text compares the exact strings, including whitespace, and does not automatically mean information was lost.

### How much does the reader matter?

All of the order-based reader's MarkItDown errors and abstentions were on the staggered layout. In `staggered-row-en.json`, K01 Bristol's three expected values are 253358, 952476 and 564563. The Markdown puts 952476 before the row and leaves the February field empty.

```text
952476
| K01 Bristol | 253358 |        | 564563 |
```

The order-based reader abstains on K01. Farther down the same page it accepts `183172 968827 989733` for K04 Leeds. In fact, 968827 belongs to March and 989733 is K05 Tokyo's February value.

A second reader accepted only one four-cell pipe row per ID with all three numeric fields complete. On the same MarkItDown outputs it assigned **8,472 correctly, 0 incorrectly and left 6,888 unassigned**. It also declined valid data that used other formats. Report coverage alongside errors when evaluating a fallback like this. Neither reader is a general Markdown parser.

For pypdf default, all 1,280 wrong-month assignments came from the reverse-painted open tables. Painting by column caused the abstentions on the grid and two-panel layouts. The layout mode and spatial control both recovered all assignments on this corpus.

## Test design

[fixtures.py](fixtures.py) generates 64 base tables, evenly split between Chinese and English station names. Every table has ten unique station IDs and thirty distinct six-digit numbers. Values, city order, text size, column spacing and vertical offsets vary across the corpus. Every base table is printed four ways, twice each, for 512 one-page PDFs. The first page in each pair paints complete rows. The second changes drawing order only.

| Layout | Second page's painting order |
|---|---|
| Grid, one ruled table | All IDs, then names, then each numeric column |
| Open table, no ruling | Each row's values painted in reverse |
| Staggered, February raised by 2 to 7 points | Complete rows painted bottom to top |
| Two ruled panels side by side | Columns painted across both panels |

[bench.py](bench.py) requires pixel equality for both pages of each pair using PDFium grayscale renders at 108 dpi. All 256 pairs passed. This is a check at one resolution and engine. It does not imply that the content streams or their semantic order are identical. All pages contain digital text with no scans. The column order is always January through March.

### What counts as correct?

- Presence checks whether each exact six-digit value appears at least once on its own page. City-name presence ignores whitespace. Neither measure tests duplication or links a value to its owner.
- [The order-based reader](scoring.py) keeps only station IDs and six-digit numbers. For a unique key, it accepts exactly three numbers before the next key or end of text. Otherwise it abstains on the entire row. It ignores line breaks, blank cells, city names and Markdown delimiters. It knows the expected column order.
- A value from another station is counted as a wrong row even if its month also changed. A value from a different month of the same station counts as a wrong column. A number never seen in the truth table would be unknown. None occurred here. An exact page has all 30 cell assignments correct.
- The spatial control uses word coordinates from pdfplumber. It chooses the rightmost preceding ID by x position within 10 vertical points of each word's center, sorts the words for each ID left to right and runs the same consumer. This tolerance is tailored to the layout family. Its performance on unseen formats is unknown.

Pinning details are in [requirements.txt](requirements.txt). Source projects include [MarkItDown](https://github.com/microsoft/markitdown), [pypdf](https://github.com/py-pdf/pypdf), [pdfplumber](https://github.com/jsvine/pdfplumber) and [pypdfium2](https://github.com/pypdfium2-team/pypdfium2).

Language alternates by seed, so offset sizes in staggered tables also differ by language. These strata help reproduce individual cases. They cannot isolate a language effect.
