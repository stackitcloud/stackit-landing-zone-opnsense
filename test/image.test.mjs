import test from 'node:test';
import assert from 'node:assert/strict';
import {generateKeyPairSync, sign} from 'node:crypto';
import {mkdtemp, writeFile, readFile, readdir, rm} from 'node:fs/promises';
import {tmpdir} from 'node:os';
import {join} from 'node:path';
import {candidate, digest, prepare, resolveRelease} from '../image.mjs';
import {promote} from '../catalogue.mjs';

const original = candidate(await readFile('candidates/26.7.11-1.json'));
const bytes = Buffer.alloc(104);
bytes.writeUInt32BE(0x514649fb);
bytes.writeUInt32BE(3,4);
bytes.writeBigUInt64BE(16n << 30n,24);
const m = {...original, bytes: bytes.length, sha256: digest(bytes)};
const initial = {schema:1,releases:[]};

function proof(manifest) {
  const results = {};
  for (const name of ['standalone','ha','configuration','failover','retry','retirement'])
    results[name] = {status:'passed', reportSha256:digest(name)};
  return {manifestSha256:digest(JSON.stringify(manifest)),imageSha256:manifest.sha256,results};
}
function add(c, manifest, evidence = proof(manifest)) {
  return promote(c, JSON.stringify(manifest), JSON.stringify(evidence));
}
test('require complete evidence for the same build and preserve previous releases', () => {
  const evidence = proof(m);
  delete evidence.results.ha;
  assert.throws(() => add(initial,m,evidence), /incomplete/);
  assert.throws(() => add(initial,m,proof(original)), /incomplete/);
  assert.throws(() => add(add(initial,m),m), /exists/);
});
test('a stable change never changes an approved selection', () => {
  const {publicKey, privateKey} = generateKeyPairSync('ed25519');
  const key = publicKey.export({type:'spki',format:'pem'});
  function select(c, pin, runtime = m) {
    const data = Buffer.from(JSON.stringify(c));
    return resolveRelease(data,sign(null,data,privateKey),key,runtime,pin);
  }
  const first = add(initial,m);
  const {lock} = select(first);
  for (const field of ['accelerator','stackitProvider','opnsenseProvider','contract']) {
    const runtime = {...m,[field]:'other'};
    assert.throws(() => select(first,undefined,runtime), /incompatible_runtime/);
    assert.throws(() => select(first,lock,runtime), /incompatible_runtime/);
  }
  const next = add(first,{...m,release:'26.7.11-2'});
  assert.equal(select(next).manifest.release,'26.7.11-2');
  assert.deepEqual(select(next,lock).lock,lock);
  assert.throws(() => select(next,null), /invalid_pin/);
  assert.throws(() => select(next,{...lock,sha256:digest('other')}), /mismatch/);
  assert.throws(() => resolveRelease(Buffer.from('{}'),Buffer.alloc(64),key), /signature/);
});
test('reject other origins and incompatible contracts', () => {
  for (const change of [{source:m.source+'?other'}, {source:m.source.replace('opnsense.', 'other.')}, {contract:2}])
    assert.throws(() => candidate(JSON.stringify({...m,...change})), /invalid_candidate/);
});
test('verify before exposing the file, clean partial downloads, never overwrite',async t => {
  const dir = await mkdtemp(join(tmpdir(),'candidate-'));
  t.after(() => rm(dir,{recursive:true,force:true}));
  const file = join(dir,'input');
  await writeFile(file,bytes);
  await assert.rejects(prepare({...m,sha256:digest('bad')},dir,file), /mismatch/);
  const bad = Buffer.from(bytes);
  bad[15] = 1;
  await writeFile(file,bad);
  await assert.rejects(prepare({...m,sha256:digest(bad)},dir,file), /header/);
  await writeFile(file,Buffer.concat([bytes,bytes]));
  await assert.rejects(prepare(m,dir,file), /too_large/);
  assert.deepEqual(await readdir(dir),['input']);
  await writeFile(file,bytes);
  const result = await prepare(m,dir,file);
  await assert.rejects(prepare(m,dir,file),{code:'EEXIST'});
  assert.deepEqual(await readFile(result),bytes);
});
