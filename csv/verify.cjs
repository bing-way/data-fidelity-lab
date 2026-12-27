'use strict';
const assert = require('node:assert/strict');
const { readFileSync } = require('node:fs');
const { resolve } = require('node:path');
const { createHash } = require('node:crypto');
const { Readable } = require('node:stream');
const { corpus, plans, split } = require('./corpus.cjs');
const orders = require('./orders.cjs');

const [file, flag, ...rest] = process.argv.slice(2);
if (!file || (flag && flag !== '--check') || rest.length) {
  console.error('Usage: node verify.cjs path/to/papaparse.js [--check]');
  process.exit(2);
}
const path = resolve(file);
const source = readFileSync(path,'utf8').replace(/\r\n/g,'\n');
const sha256 = createHash('sha256').update(source).digest('hex');
const snapshot = require('./snapshots.json').find(x => x.sha256 === sha256);
if (flag === '--check' && !snapshot) throw new Error('Source does not match a pinned snapshot');
const Papa = require(path);
const examples = {};
const same = (a,b) => JSON.stringify(a) === JSON.stringify(b);

function read(chunks, opts) {
  return new Promise((ok, reject) => Papa.parse(Readable.from(chunks), {
    ...opts, error:reject, complete:r => ok({rows:r.data, codes:r.errors.map(e => e.code)})
  }));
}
function duplex(chunks, opts) {
  return new Promise((ok, reject) => {
    const parser = Papa.parse(Papa.NODE_STREAM_INPUT, {...opts});
    const rows = [];
    parser.on('data', row => rows.push(row));
    parser.once('error', reject);
    parser.once('end', () => ok(rows));
    for (let i=0; i<chunks.length-1; ++i) parser.write(chunks[i]);
    parser.end(chunks.at(-1));
  });
}

async function valid(encoding) {
  const totals = {plans:0, readWrong:0, readDiagnosticsOnly:0, duplexWrong:0, wholeFailed:0};
  const cases = corpus();
  assert.equal(cases.length, 336);
  for (const {id, input, rows, eol} of cases) {
    const opts = {delimiter:',', newline:eol, encoding};
    const buf = Buffer.from(input, encoding);
    assert.equal(buf.toString(encoding), input);
    for (const {kind, cuts} of plans(buf)) {
      const a = await read(split(buf,cuts), opts);
      const b = await duplex(split(buf,cuts), opts);
      const badRead = !same(a.rows, rows), badDuplex = !same(b, rows);
      ++totals.plans;
      if (badRead) ++totals.readWrong;
      else if (a.codes.length) ++totals.readDiagnosticsOnly;
      if (badDuplex) ++totals.duplexWrong;
      if (badRead || badDuplex || a.codes.length) {
        if (kind === 'whole') ++totals.wholeFailed;
        const type = badRead || badDuplex ? 'data' : 'diagnostic';
        examples[encoding + '-' + type] ??= {id, input, cuts, expected:rows, read:a, duplex:b};
      }
    }
  }
  assert.equal(totals.plans, encoding === 'utf8' ? 9147 : 14318);
  return totals;
}

function* malformed() {
  for (const newline of ['\n','\r\n']) {
    for (const prefix of ['', 'id,note'+newline]) {
      for (const word of ['a','abc','0123']) {
        const q = '"' + word + '"b';
        for (const bad of [q+'"', q+newline+'c"', q+newline+'c'+newline+'d"', q+'z"']) {
          for (const row of [bad+',p','p,'+bad]) {
            yield {input:prefix+row+newline+'e,f', newline, code:'InvalidQuotes'};
          }
        }
        // A lone unfinished field without any record boundary needs just one test.
        if (prefix || newline === '\n') yield {input:prefix+'p,"'+word, newline, code:'MissingQuotes'};
      }
    }
  }
}
async function negative() {
  const totals = {plans:0, unexpectedControls:0, repeatedCode:0, otherCodes:0, dataMismatch:0};
  const cases = [...malformed()];
  assert.equal(new Set(cases.map(t => t.input)).size, 105);
  for (const {input,newline,code} of cases) {
    const opts = {newline, delimiter:',', encoding:'utf8'};
    const whole = Papa.parse(input,{...opts});
    const expected = whole.errors.map(e => e.code);
    if (!same(expected,[code])) ++totals.unexpectedControls;
    const buf = Buffer.from(input);
    for (const {cuts} of plans(buf)) {
      const {rows,codes} = await read(split(buf,cuts),opts);
      ++totals.plans;
      if (!same(rows,whole.data)) ++totals.dataMismatch;
      if (!same(codes,expected)) {
        if (expected.length === 1 && codes.length > 1 && codes.every(c => c === expected[0]))
          ++totals.repeatedCode;
        else ++totals.otherCodes;
        examples.negative ??= {input, newline, cuts, expected, codes};
      }
    }
  }
  assert.equal(totals.plans, 2505);
  return totals;
}
async function run() {
  const summary = {
    utf8:await valid('utf8'), utf16le:await valid('utf16le'),
    malformed:await negative(), orders:await orders(Papa,examples)
  };
  console.log(JSON.stringify({node:process.version, sha256, commit:snapshot?.commit, summary, examples},null,2));
  if (flag === '--check') {
    assert.deepEqual(summary, snapshot.summary);
    console.error('Snapshot matches, including any expected discrepancies.');
  }
}
run().catch(err => { console.error(err); process.exitCode = 1; });
