import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {checkReport} from '../evidence.mjs';
import {digest} from '../image.mjs';

const raw = readFileSync('candidates/26.7.11-1.json');
const m = JSON.parse(raw);
const job = {name:'qualify (single)',conclusion:'success',steps:[
  'Provision or restore for cleanup','Preserve encrypted recovery checkpoint',
  'Verify appliance and policy','Destroy and check cloud inventory'
].map(name=>({name,conclusion:'success'}))};
const log = ['Cloud inventory clean',JSON.stringify({release:m.release,manifestSha256:digest(JSON.stringify(m)),
  sha256:m.sha256,checks:['size','sha256','qcow2-header']}),'single create 10','single no-op 10',
  'single 0 TLS certificate verified via console','{"status": "initialized", "accounts_changed": 1}',
  '{"status": "verified", "accounts_changed": 0}','single 0 login, retry and interfaces verified',
  'single alias create, update and deletion verified on all nodes','single delete 10',
  'single empty state verified','Cloud inventory clean'];
test('only accept complete ordered evidence for this exact image and job',()=>{
  const text = log.join('\n');
  checkReport(raw,'single',job,text);
  for (let i=0;i<log.length;i++)
    assert.throws(()=>checkReport(raw,'single',job,log.filter((_,idx)=>idx!==i).join('\n')));
  assert.throws(()=>checkReport(raw,'ha',job,text));
  assert.throws(()=>checkReport(raw,'single',{...job,conclusion:'failure'},text));
  assert.throws(()=>checkReport(raw,'single',{...job,steps:job.steps.slice(1)},text));
  assert.throws(()=>checkReport(raw,'single',job,text.replace(m.sha256,digest('other'))));
});
