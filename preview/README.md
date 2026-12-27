# A CSV preview can finish without delivering the row

[Issue #618](https://github.com/mholt/PapaParse/issues/618) reports that `complete` can be skipped when Papa Parse combines `preview` and `step`. We checked two proposed solutions against separate row and completion expectations. A [two-line adjustment](step-count.patch) to [#1240](https://github.com/mholt/PapaParse/pull/1240) takes the counting idea from [#1150](https://github.com/mholt/PapaParse/pull/1150). It passed both the string and Node stream probes below.

## Two examples

On the #1240 revision, `complete` runs once and the array is **empty**. Our application expects the first nonempty data row, `[['0', 'v0']]`. Removing the two blank lines or using `fastMode: false` recovers it.

```js
const rows = [];
Papa.parse('\n\n0,v0\n1,v1', {
  delimiter: ',', newline: '\n', skipEmptyLines: true, preview: 1,
  step: r => rows.push(r.data),
  complete: () => console.log(rows)
});
```

On the #1150 revision, the duplex stream below delivers one row and emits `end`. Its writable side did not emit `finish` even after a separate one-second check. #1240 and the adjusted build both emitted the two events.

```js
const s = Papa.parse(Papa.NODE_STREAM_INPUT, {
  delimiter: ',', newline: '\n', preview: 1
});
s.on('data', row => console.log(row));
s.on('end', () => console.log('end'));
s.on('finish', () => console.log('finish'));
s.write('0,v0\n1,v1\n');
s.end('2,v2\n');
```

## Comparison

Windows, Node v24.19.0, unminified source. Each row covers 10,368 string configurations with a positive limit and 400 in-memory stream configurations. Counts are per configuration. [Machine-readable results](results.json) include the first failing strings, source digests and breakdowns.

| Revision | Wrong string rows | Missing string completion | Readable completion count ≠ 1 | Duplex end count ≠ 1 | Duplex finish count ≠ 1 |
|---|---:|---:|---:|---:|---:|
| [#1240 base](https://github.com/mholt/PapaParse/blob/c2a4dc1d00b894c362dc4687db11f28a6253df93/papaparse.js) | 331 | 6,398 | 43 | 43 | 0 |
| [#1240 head](https://github.com/inj-src/PapaParse/blob/21406cd06949621d08dcf2f80913422290d6036c/papaparse.js) | 331 | 0 | 0 | 0 | 0 |
| [#1150 head](https://github.com/ryanchou1994/PapaParse/blob/f6bdac1156ee2d5742e88ca84252024c113d60cf/papaparse.js) | 0 | 0 | 0 | 0 | 88 |
| #1240 + local adjustment | 0 | 0 | 0 | 0 | 0 |

At review time #1240 was open and #1150 was closed without merging. The latter is a historical comparison from a different base. Comparing #1240 with the local adjustment isolates the counting change. The patch needs #1240's handling of internal aborts and stream completion. We have not submitted it upstream.

- [String inputs](verify.cjs) contain 2, 4 or 7 known two-field rows. Limits are 1, 2, 3 and 5. We vary headers, LF/CRLF, final terminator, whole input or configured chunk sizes 1/3/16, automatic mode, forced slow mode and quoted values. There are nine gap placements including no gaps, blank lines and comments. The expected data are the first N generated records in order, capped at the available row count. We count completion calls before the synchronous parse returns. Diagnostics cover errors delivered to `step`.
- The same 2,592 configurations without a limit passed on all four builds, along with eight explicit abort controls per build. All 331 discrepancies involved unquoted automatic parsing. The fast path compares a physical line index to the limit, so it can finish early when several skipped lines precede a record. The adjusted parser leaves the limit to the wrapper that counts delivered rows after filtering.
- [Stream inputs](streams.cjs) use six rows, four prefixes, two quoting modes, five chunk sizes and five limits. Each API has 160 configurations at or beyond the limit and 40 controls below it. We check data and both sides of completion after eight `setImmediate` turns, then destroy the fixture stream. For Readable input we check the source's `end` and Papa's `complete`. For Duplex we check `finish` and `end`. Every stream returned the expected rows. Missed events are observations within this horizon. These probes do not cover browser workers, files, slow producers or backpressure under load.

## Upstream Node regression suite

We ran the two upstream Node test files at the #1240 head against both that revision and the local adjustment. On this Windows host, both runs passed 275 tests, had 25 pending and timed out on the same [pause/resume test for #636](https://github.com/inj-src/PapaParse/blob/21406cd06949621d08dcf2f80913422290d6036c/tests/node-tests.js#L47). That test pauses and resumes for each of 2,001 rows and sets a 30-second limit.

In a temporary copy we changed only that test's `this.timeout(30000)` to `this.timeout(120000)`. The assertions and library code stayed the same. Both then passed **276 tests** with **25 pending**. The individual test took 30.960 seconds on #1240 and 30.813 seconds on the local adjustment. These are single observations on a busy machine. We cannot claim a clean run under the original timeout or a speed improvement.

To repeat the upstream portion, use a disposable checkout of [the pinned source and tests](https://github.com/inj-src/PapaParse/tree/21406cd06949621d08dcf2f80913422290d6036c). We used Node v24.19.0, Mocha 12.0.3 and Chai 4.5.0. Run `mocha tests/node-tests.js tests/test-cases.js` from that checkout, then repeat with the patch applied to `papaparse.js`. If testing an extended timeout, change only the line in the #636 Node test. We did not run the browser suite.

## Reproduce

From this directory use a fresh temporary directory **outside any Git checkout**, Node 24 and Git. Here are PowerShell commands to fetch the three pinned source files. Inspect the files before executing them. [The upstream MIT license](LICENSE.papaparse) covers the patch context.

```powershell
$d = (New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid().ToString()))).FullName
$raw = 'https://raw.githubusercontent.com'
Invoke-WebRequest "$raw/mholt/PapaParse/c2a4dc1d00b894c362dc4687db11f28a6253df93/papaparse.js" -OutFile "$d/base.cjs"
Invoke-WebRequest "$raw/inj-src/PapaParse/21406cd06949621d08dcf2f80913422290d6036c/papaparse.js" -OutFile "$d/pr1240.cjs"
Invoke-WebRequest "$raw/ryanchou1994/PapaParse/f6bdac1156ee2d5742e88ca84252024c113d60cf/papaparse.js" -OutFile "$d/pr1150.cjs"
Copy-Item -LiteralPath "$d/pr1240.cjs" -Destination "$d/papaparse.js"
$patch = (Resolve-Path step-count.patch).Path
git -C $d -c core.autocrlf=false apply $patch
Copy-Item -LiteralPath "$d/papaparse.js" -Destination "$d/candidate.cjs"
node compare.cjs $d --check
```

Run `node verify.cjs FILE` or `node streams.cjs FILE` to inspect a different trusted local build. `compare.cjs` uses the filenames above and compares every measurement including LF-normalized SHA-256. A matching report reproduces the documented failures too.
