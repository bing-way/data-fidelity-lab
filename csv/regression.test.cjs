'use strict';
// Copy this one file next to any papaparse.js, then run node --test regression.test.cjs.
// Or set PAPA_FILE to the relative/absolute file you want to check (relative to cwd).
const { test }=require('node:test');
const assert=require('node:assert/strict');
const { Readable }=require('node:stream');
const { resolve }=require('node:path');
const Papa=require(resolve(process.env.PAPA_FILE || './papaparse.js'));
const opts={delimiter:',', newline:'\r\n'};
function read(chunks,encoding='utf8'){
  return new Promise((ok,reject)=>Papa.parse(Readable.from(chunks),{...opts,encoding,error:reject,
    complete:r=>ok({rows:r.data,codes:r.errors.map(e=>e.code)})}));
}
async function pipe(chunks,encoding){
  const parser=Papa.parse(Papa.NODE_STREAM_INPUT,{...opts,encoding});
  const rows=[];
  parser.on('data',row=>rows.push(row));
  return new Promise((ok,reject)=>{
    parser.on('error',reject);
    parser.on('end',()=>ok(rows));
    Readable.from(chunks).pipe(parser);
  });
}
for(const encoding of ['utf8','utf16le']){
  for(const mode of ['read','pipe']){
    test(mode+' preserves every split of '+encoding+' including escaped quotes',async()=>{
      const bytes=Buffer.from('茶,"a""b🍵"\r\né,𠮷',encoding);
      const expected=[['茶','a"b🍵'],['é','𠮷']];
      for(let i=1;i<bytes.length;i++){
        const chunks=[bytes.subarray(0,i),bytes.subarray(i)];
        const rows=mode==='read'?(await read(chunks,encoding)).rows:await pipe(chunks,encoding);
        assert.deepEqual(rows,expected,'byte cut '+i);
      }
    });
  }
}
test('no InvalidQuotes when the record delimiter straddles buffers',async()=>{
  const r=await read([Buffer.from('a,"b"\r'),Buffer.from('\nc,d')]);
  assert.deepEqual(r,{rows:[['a','b'],['c','d']],codes:[]});
});
test('one malformed quote in a multiline field is reported once',async()=>{
  const r=await read([Buffer.from('"a"b\r\n'),Buffer.from('c",d\r\ne,f')]);
  assert.deepEqual(r.codes,['InvalidQuotes']);
});
test('an actual unterminated field is still reported',async()=>{
  const r=await read([Buffer.from('a,"b'),Buffer.from('c')]);
  assert.deepEqual(r.codes,['MissingQuotes']);
});
