import {execFileSync} from 'node:child_process';
import {readFileSync, unlinkSync} from 'node:fs';
import {resolve} from 'node:path';
import {candidate, prepare} from './image.mjs';

const [file, checkout, local] = process.argv.slice(2);
const m = candidate(readFileSync(file));
const cwd = resolve(checkout);
const commit = execFileSync('git',['rev-parse','HEAD'],{cwd,encoding:'utf8'}).trim();
if (commit !== m.accelerator) throw Error('wrong_accelerator');
const lock = readFileSync(resolve(cwd,'src/.terraform.lock.hcl'),'utf8');
for (const [provider,version] of [['stackitcloud/stackit',m.stackitProvider],['browningluke/opnsense',m.opnsenseProvider]]) {
  const block = lock.split('provider "registry.opentofu.org/' + provider + '" {')[1]?.split('}')[0];
  if (block?.match(/version\s*=\s*"([^"]+)"/)?.[1] !== version) throw Error('wrong_provider');
}
const run = (bin,...args) => execFileSync(bin,args,{cwd,stdio:'inherit'});
const image = await prepare(m,resolve(cwd,'src'),local);
try {
  run('python3','-m','unittest','discover','-s','src/tests','-p','test_firewall_*.py');
  run('python3','src/tests/check-firewall-ephemeral.py');
  run('tofu','-chdir=src','init','-backend=false','-input=false','-lockfile=readonly','-no-color');
  run('tofu','-chdir=src','test','-filter=tests/hub_spoke_firewall.tftest.hcl','-no-color');
  console.log(JSON.stringify({scope:'mock-provider-plans',commit,release:m.release,sha256:m.sha256}));
} finally {
  unlinkSync(image);
}
