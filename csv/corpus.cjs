'use strict';
// Synthesize known cell values first. The parser's output never defines expected data.
const assert = require('node:assert/strict');
const values = [
  'z', '', '42', '001', 'Ä', 'é', 'e\u0301', '茶', '上海', '北京大学', '資料',
  '東京', '서울', 'عربي', 'हिंदी', 'Київ', '🍵', '👩🏽‍💻', '🇨🇳', '𠮷野家',
  'a,b', '"', 'a""b', 'a\nb', 'x\r\ny', 'a"b,c', '一,"二"\r\n三', ' x '
];
const labels = ['first', 'middle', 'last', 'quoted-first', 'quoted-last', 'mixed'];
function corpus() {
  const out = [], seen = new Set();
  for (const eol of ['\n', '\r\n']) {
    for (const [vi, v] of values.entries()) {
      const templates = [
        [[v,'b'], ['c','d']],
        [['k','v','n'], ['1',v,'0'], ['2','q','1']],
        [['a',v], ['c','d']],
        [[v,'x'], ['y','z']],
        [['a',v], ['x','y']],
        [['id','note'], ['1','"'+v+'",\r\n'+v], ['2',v+'終']]
      ];
      for (const [ti, rows] of templates.entries()) {
        const quoteAll = ti === 3 || ti === 4;
        const cell = x => quoteAll || /[,"\r\n]/.test(x) ? '"' + x.replaceAll('"','""') + '"' : x;
        const input = rows.map(row => row.map(cell).join(',')).join(eol);
        if (seen.has(input)) continue;
        seen.add(input);
        const id = (eol === '\n' ? 'LF' : 'CRLF') + '-' + vi + '-' + labels[ti];
        out.push({id, eol, input, rows});
      }
    }
  }
  return out;
}
function* plans(buf) {
  yield {kind:'whole', cuts:[]};
  for (let i=1; i<buf.length; ++i) yield {kind:'single',cuts:[i]};
  for (const width of [1,2,3,5,7,11]) {
    const cuts = [];
    for (let i=width; i<buf.length; i+=width) cuts.push(i);
    if (cuts.length>1) yield {kind:'multi',cuts};
  }
}
function split(buf, cuts) {
  let prev = 0;
  const chunks = [...cuts,buf.length].map(i => {
    assert(i>prev && i<=buf.length);
    const chunk = buf.subarray(prev,i);
    prev=i;
    return chunk;
  });
  assert(Buffer.concat(chunks).equals(buf));
  return chunks;
}
module.exports = {corpus, plans, split};
if (require.main === module) console.log(JSON.stringify(corpus(), null, 2));
