// Supply a trusted local, unminified Papa Parse checkout. No packages or network.
'use strict';
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { createHash } = require('node:crypto');
const { isDeepStrictEqual: equal } = require('node:util');
const assert = require('node:assert/strict');

const gaps = {
  plain: [], blank: [''], doubleBlank: ['', ''],
  comments: ['#first', '#second'], mixed: ['#note', '']
};
const stats = () => ({
  cases: 0, wrongRows: 0, missingComplete: 0, repeatedComplete: 0,
  diagnostic: 0, failedEitherContract: 0
});

function probe(Papa, opts) {
  const { count, header, mode, preview, newline, terminal, chunkSize, gap, position } = opts;
  const data = Array.from({ length: count }, (_, i) => [String(i), 'v' + i]);
  const lines = data.map(([a, b]) => a + ',' + (mode === 'quoted' ? '"' + b + '"' : b));
  lines.splice(position, 0, ...gaps[gap]);
  if (header) lines.unshift('id,value');
  const input = lines.join(newline) + (terminal ? newline : '');
  const expected = data.slice(0, preview || count).map(([id, value]) => header ? { id, value } : [id, value]);
  const rows = [];
  let complete = 0, diagnostic = false;
  const config = {
    header, delimiter: ',', newline, preview, skipEmptyLines: true, comments: '#',
    step(result) { rows.push(result.data); diagnostic ||= result.errors.length !== 0; },
    complete() { complete++; }
  };
  if (chunkSize) config.chunkSize = chunkSize;
  if (mode === 'slow') config.fastMode = false;
  Papa.parse(input, config);
  return { wrongRows: !equal(rows, expected), complete, diagnostic, input, expected, rows };
}

function record(s, r) {
  s.cases++;
  s.wrongRows += Number(r.wrongRows);
  s.missingComplete += Number(!r.complete);
  s.repeatedComplete += Number(r.complete > 1);
  s.diagnostic += Number(r.diagnostic);
  s.failedEitherContract += Number(r.wrongRows || r.complete !== 1);
}

function run(file) {
  const Papa = require(resolve(file));
  const bytes = readFileSync(file, 'utf8').replaceAll('\r\n', '\n');
  const report = {
    node: process.version,
    sha256LF: createHash('sha256').update(bytes).digest('hex'),
    all: stats(), noLimit: stats(), byGap: {}, byMode: {}, byChunkSize: {}, abortControls: 0
  };
  const flags = [false, true];
  for (const gap of Object.keys(gaps))
  for (const position of (gap === 'plain' ? [0] : [0, 1]))
  for (const mode of ['auto', 'slow', 'quoted'])
  for (const header of flags)
  for (const newline of ['\n', '\r\n'])
  for (const terminal of flags)
  for (const count of [2, 4, 7])
  for (const preview of [0, 1, 2, 3, 5])
  for (const chunkSize of [0, 1, 3, 16]) {
    const opts = { gap, position, mode, header, newline, terminal, count, preview, chunkSize };
    const r = probe(Papa, opts);
    if (!preview) {
      record(report.noLimit, r);
      continue;
    }
    record(report.all, r);
    record(report.byGap[gap] ??= stats(), r);
    record(report.byMode[mode] ??= stats(), r);
    record(report.byChunkSize[chunkSize || 'whole'] ??= stats(), r);
    if (r.wrongRows && !report.firstWrongRows) report.firstWrongRows = { opts, ...r };
    if (!r.complete && !report.firstMissingComplete) report.firstMissingComplete = { opts, ...r };
  }
  for (const chunkSize of [0, 1, 3, 16])
  for (const header of flags) {
    let steps = 0;
    const states = [];
    Papa.parse((header ? 'x,y\n' : '') + '1,2\n3,4\n5,6', {
      header, delimiter: ',', newline: '\n', chunkSize, preview: 2,
      step(row, parser) { steps++; parser.abort(); },
      complete(r) { states.push(r.meta.aborted); }
    });
    assert.equal(steps, 1);
    assert.deepEqual(states, [true]);
    report.abortControls++;
  }
  assert.equal(report.all.cases, 10368);
  assert.equal(report.noLimit.cases, 2592);
  return report;
}

if (require.main === module) {
  if (!process.argv[2]) throw Error('Usage: node verify.cjs /path/to/papaparse.js');
  console.log(JSON.stringify(run(process.argv[2]), null, 2));
}
module.exports = run;
