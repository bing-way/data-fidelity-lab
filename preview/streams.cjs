// Bounded in-memory Node stream probes. No I/O, clocks or sleeps.
'use strict';
const { resolve } = require('node:path');
const { Readable } = require('node:stream');
const { isDeepStrictEqual: equal } = require('node:util');
const turn = () => new Promise(resolve => setImmediate(resolve));

async function probe(Papa, api, prefix, quoted, size, preview) {
  const data = Array.from({length: 6}, (_, i) => [String(i), 'v' + i]);
  const input = prefix + data.map(([a,b]) => a + ',' + (quoted ? '"' + b + '"' : b)).join('\n') + '\n';
  const chunks = [];
  size ||= input.length;
  for (let i = 0; i < input.length; i += size) chunks.push(input.slice(i, i + size));
  const config = { skipEmptyLines: true, delimiter: ',', newline: '\n', comments: '#', preview };
  const rows = [];
  const state = { ends: 0, finish: 0, errors: 0 };
  const error = () => state.errors++;
  let stream;
  if (api === 'readable') {
    stream = Readable.from(chunks);
    stream.on('end', () => state.finish++);
    Papa.parse(stream, { ...config, error, step(r) { rows.push(r.data); },
                         complete() { state.ends++; } });
  } else {
    stream = Papa.parse(Papa.NODE_STREAM_INPUT, config);
    stream.on('error', error);
    stream.on('data', row => rows.push(row));
    stream.on('end', () => state.ends++);
    stream.on('finish', () => state.finish++);
    for (const part of chunks) stream.write(part);
    stream.end();
  }
  // With this synchronous in-memory source, nextTick events normally run
  // before the first check phase. Set an explicit observation horizon.
  for (let i = 0; i < 8; i++) await turn();
  stream.destroy();
  return { ...state, wrongRows: !equal(rows, data.slice(0, preview)) };
}

async function run(file) {
  const Papa = require(resolve(file));
  const report = {};
  for (const api of ['readable', 'duplex']) {
    for (const prefix of ['', '\n\n', '#first\n#second\n', '#note\n\n'])
    for (const quoted of [false, true])
    for (const size of [0, 1, 3, 8, 16])
    for (const preview of [1, 2, 5, 6, 7]) {
      const s = report[api + (preview === 7 ? 'BelowLimit' : 'AtOrOverLimit')] ??= {
        cases: 0, wrongRows: 0, badCompletionCount: 0, badSourceOrWriteFinishCount: 0,
        missingCompletion: 0, missingFinish: 0, reportedErrors: 0, failedAny: 0
      };
      const r = await probe(Papa, api, prefix, quoted, size, preview);
      s.cases++;
      s.wrongRows += Number(r.wrongRows);
      s.badCompletionCount += Number(r.ends !== 1);
      s.badSourceOrWriteFinishCount += Number(r.finish !== 1);
      s.missingCompletion += Number(r.ends === 0);
      s.missingFinish += Number(r.finish === 0);
      s.reportedErrors += r.errors;
      s.failedAny += Number(r.wrongRows || r.ends !== 1 || r.finish !== 1 || r.errors > 0);
    }
  }
  return report;
}
if (require.main === module) {
  if (!process.argv[2]) throw Error('Usage: node streams.cjs /path/to/papaparse.js');
  run(process.argv[2]).then(r => console.log(JSON.stringify(r, null, 2)));
}
module.exports = run;
