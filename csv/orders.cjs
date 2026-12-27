'use strict';
const { createReadStream, writeFileSync, unlinkSync } = require('node:fs');
const { join } = require('node:path');
const { randomUUID } = require('node:crypto');
const { pipeline } = require('node:stream/promises');
const { Writable } = require('node:stream');
const assert = require('node:assert/strict');

const N = 100000;
const names = ['茶🍵','上海','東京','München','دفتر','👩🏽‍💻','𠮷野家','台北','新宿駅','서울'];
const notes = ['到店自取','送至前台','货架 A-17','一份,"特选"','line 1\r\nline 2'];
function order(i) {
  return [String(i+1).padStart(8,'0'), names[i%names.length],
          notes[Math.floor(i/10)%notes.length], String(i%97+1)+' 份'];
}
const serialize = row => row.map(v => '"' + v.replaceAll('"','""') + '"').join(',');

async function check(Papa, file, highWaterMark, predecode) {
  const parser = Papa.parse(Papa.NODE_STREAM_INPUT, {delimiter:',', newline:'\r\n', encoding:'utf8'});
  const input = createReadStream(file, {highWaterMark, ...(predecode ? {encoding:'utf8'} : {})});
  let rows = 0, wrong = 0, first;
  const sink = new Writable({objectMode:true, write(row, enc, done) {
    const expected = order(rows);
    if (rows < N && (row.length !== expected.length || row.some((v,i) => v !== expected[i]))) {
      first ??= {expected, actual:row};
      ++wrong;
    }
    ++rows;
    done();
  }});
  await pipeline(input, parser, sink);
  return {rows, wrong, first};
}

module.exports = async function orders(Papa, examples) {
  const file = join(__dirname, 'orders-' + randomUUID() + '.csv');
  const data = Array.from({length:N}, (_,i) => serialize(order(i))).join('\r\n');
  assert.equal(Buffer.byteLength(data), 4820719);
  writeFileSync(file, data, {flag:'wx'});
  try {
    const out = {buffers:[], predecoded:[], rowCountErrors:0};
    for (const kb of [4,16,64,256]) {
      for (const pre of [false,true]) {
        const mode = pre ? 'predecoded' : 'buffers';
        const {rows, wrong, first} = await check(Papa, file, kb*1024, pre);
        out[mode].push(wrong);
        if (rows !== N) ++out.rowCountErrors;
        if (wrong || rows !== N) examples[mode + '-' + kb + 'KiB'] = {rows, first};
      }
    }
    return out;
  } finally {
    unlinkSync(file); // Only our own exclusively created fixture.
  }
};
