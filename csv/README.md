# CSV fidelity across stream boundaries

A small file can reveal a large import bug. Split a UTF-8 character between two buffers and an importer can deliver every row with different text. In the baseline below, a 64 KiB read split order `00001360`. Its pickup note changed from `到店自取` to `到店自��`.

## Run on a local build

Use Node.js 20 or newer and a trusted CommonJS-compatible [Papa Parse](https://github.com/mholt/PapaParse) source file. Run the commands from this directory. No packages, upstream code or input data are bundled. The runner executes the supplied file locally.

```sh
node verify.cjs ./papaparse.js
node --test regression.test.cjs
```

- [verify.cjs](verify.cjs) prints JSON with counts and the first example in each failure category. A normal exit means measurement completed. Redirect stdout to save a report.
- [regression.test.cjs](regression.test.cjs) runs seven independent pass/fail tests. This file also works by itself next to a parser. Set `PAPA_FILE` to select another path relative to your working directory.
- For a pinned source below, run `node verify.cjs ./papaparse.js --check`. The command checks the SHA-256 of the source with line endings normalized to LF, then requires the counts to match [snapshots.json](snapshots.json), including known failures. Unrecognized files fail this check before loading.
- `node corpus.cjs` emits all 336 valid fixtures with expected rows. The order test temporarily writes a unique 4.8 MB file in this directory and removes it after the run.

## Measurements

Windows x64, Node 24.19.0. Each link points to the specific upstream source measured. The three pull requests come from different branches and address two separate issues. Compare the columns relevant to each fix.

| Source | Plans with data errors¹ per API | Diagnostics-only plans¹ | Repeated code² | Wrong orders at 64 KiB | Tests passed |
|---|---:|---:|---:|---:|---:|
| [Base of #1238](https://github.com/mholt/PapaParse/blob/c2a4dc1d00b894c362dc4687db11f28a6253df93/papaparse.js) | 9,984 | 465 | 974 | 18 | 1/7 |
| [#1238 · e1f115b](https://github.com/cangercat/PapaParse/blob/e1f115bc6a11580fdef3af95e38a74fe80f18d43/papaparse.js) | 0 | 753 | 974 | 0 | 5/7 |
| [#1127 · 24b58d7](https://github.com/Jian-Zhang08/PapaParse/blob/24b58d7d550610bbd1af21961c19ed190bc5dfb7/papaparse.js) | 9,984 | 118 | 508 | 18 | 2/7 |
| [#1169 · e163103](https://github.com/Trunal2005/PapaParse/blob/e1631037810403c6c4738131f1a8d00be4ac29e7/papaparse.js) | 9,984 | 118 | 0 | 18 | 3/7 |

¹ Counts of **input plans**, each representing one text, encoding and sequence of chunk boundaries. Each API gets 23,465 plans and has its own counts. Both APIs happened to produce equal numbers of plans with incorrect data. Only the Readable interface exposes the complete diagnostics used here. Plans with both incorrect data and diagnostics count under incorrect data only. Correcting data may therefore move a plan into the diagnostics-only column.

² Counts of malformed input plans where the stream repeated a code that whole-string parsing reported once. The 2,505 malformed plans are separate from the valid inputs.

### Character and record boundaries

[corpus.cjs](corpus.cjs) starts with known cells, then encodes them as CSV. It covers 28 values, six layouts, LF and CRLF. For each of UTF-8 and UTF-16LE, the runner checks one whole buffer, every possible two-buffer split and fixed widths of 1, 2, 3, 5, 7 and 11 bytes when they produce at least three buffers. This gives 672 whole controls, 19,208 single cuts and 3,585 multi-cut plans. The delimiter and newline are explicit. All whole controls passed.

[PR #1238](https://github.com/mholt/PapaParse/pull/1238) preserved every expected field on both Node APIs. The 753 remaining Readable diagnostics occurred on CRLF inputs. A separate [quoted CRLF issue](https://github.com/mholt/PapaParse/issues/1103) is covered by test five.

### Malformed controls

For 105 malformed ASCII inputs the probe checks the stream against the same parser's whole-string data and error codes. All four sources produced one expected code per whole string. In the stream runs, only code repetition varied. The example below triggers duplicate `InvalidQuotes` reports on the pinned #1127 commit and one on #1169.

```js
const chunks = [Buffer.from('"a"b\r\n'), Buffer.from('c",d\r\ne,f')];
```

Test six uses this split. The comparison checks consistency without prescribing how a parser should recover malformed data.

### Simulated order imports

[orders.cjs](orders.cjs) compares every column by position in 100,000 synthetic UTF-8 orders, including multiline notes. Snapshot arrays use read sizes of 4, 16, 64 and 256 KiB, in that order. Every run returned exactly 100,000 rows. The base produced 303, 76, 18 and 5 wrong rows with binary reads. Setting `encoding: 'utf8'` on the **file stream** kept the text intact in all four builds. The parser itself was configured for UTF-8 throughout.

These are deterministic stress cases. They do not measure production error rates, browser behavior, delimiter inference, throughput or performance with slow consumers.
