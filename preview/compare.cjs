// Repeat both matrices for the four pinned source files.
'use strict';
const {join} = require('node:path');
const {readFileSync} = require('node:fs');
const {createHash} = require('node:crypto');
const assert = require('node:assert/strict');
const strings = require('./verify.cjs');
const streams = require('./streams.cjs');

async function main() {
  const dir = process.argv[2];
  if (!dir) throw Error('Usage: node compare.cjs FOLDER [--check]');
  const results = {};
  const names = ['base', 'pr1240', 'pr1150', 'candidate'];
  const expected = process.argv.includes('--check') ? require('./results.json') : null;
  if (expected) {
    for (const name of names) {
      const source = readFileSync(join(dir, name + '.cjs'), 'utf8').replaceAll('\r\n', '\n');
      assert.equal(createHash('sha256').update(source).digest('hex'), expected[name].sha256LF,
                   'Unexpected input for ' + name);
    }
  }
  for (const name of names) {
    const file = join(dir, name + '.cjs');
    const {node, ...report} = strings(file);
    results[name] = { ...report, streams: await streams(file) };
  }
  if (expected) {
    assert.deepEqual(results, expected);
    console.log('Reproduced all four reports under Node ' + process.version);
  } else {
    console.log(JSON.stringify(results, null, 2));
  }
}
main().catch(error => { console.error(error); process.exitCode = 1; });
