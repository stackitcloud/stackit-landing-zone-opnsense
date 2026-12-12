import {execFileSync} from 'node:child_process';
import {readFileSync as read, writeFileSync as write, mkdirSync} from 'node:fs';
import {sign,verify} from 'node:crypto';
import {candidate,digest,resolveRelease} from './image.mjs';
import {checkReport} from './evidence.mjs';
import {promote} from './catalogue.mjs';

const {RELEASE, GITHUB_REPOSITORY:repo,GITHUB_SHA:commit} = process.env;
if (!/^\d+\.\d+\.\d+-[1-9]\d*$/.test(RELEASE)) throw Error('invalid_release');
const file = 'candidates/'+RELEASE+'.json';
const raw = read(file);
const m = candidate(raw);
if (m.release !== RELEASE) throw Error('wrong_release');
const gh = (...args) => execFileSync('gh',args,{encoding:'utf8', maxBuffer:16*1024*1024});
async function jobLog(id) {
  // Read as data. Raw logs may contain terminal control codes and sensitive values.
  const path = 'repos/'+repo+'/actions/jobs/'+id+'/logs';
  if (!process.env.GITHUB_ACTIONS) return gh('api',path);
  const headers = {authorization:'Bearer '+process.env.GH_TOKEN};
  const link = await fetch('https://api.github.com/'+path,{headers,redirect:'manual'});
  if (link.status !== 302) throw Error('job_log_redirect_'+link.status);
  const url = new URL(link.headers.get('location'));
  if (url.protocol !== 'https:') throw Error('invalid_log_url');
  const log = await fetch(url,{redirect:'error'}).catch(()=>{throw Error('log_unavailable')});
  if (!log.ok) throw Error('log_status_'+log.status);
  return log.text();
}
const api = path => JSON.parse(gh('api','repos/'+repo+'/'+path));
const key = read('release-key.pem');
const bytes = value => Buffer.from(JSON.stringify(value)+'\n');
const reports = {};
const warnings = [];
for (const topology of ['single','ha','integration']) {
  const offline = topology === 'integration';
  const workflow = offline ? 'consumer.yml' : 'live.yml';
  const id = process.env[topology.toUpperCase()+'_RUN'];
  if (!/^[1-9]\d+$/.test(id)) throw Error('invalid_run');
  const base = 'actions/runs/'+id;
  const run = api(base);
  if (run.head_branch !== 'main' || run.head_repository.full_name !== repo ||
      run.path !== '.github/workflows/'+workflow || run.status !== 'completed' ||
      !['workflow_dispatch',...(offline ? ['push'] : [])].includes(run.event) ||
      !/^[a-f0-9]{40}$/.test(run.head_sha)) throw Error('untrusted_run');
  execFileSync('git',['merge-base','--is-ancestor',run.head_sha,commit]);
  const files = [file,run.path,'image.mjs',...(offline ? ['consumer.mjs'] :
    ['cli.mjs','fixture.py','identity.py','hosted.py','appliance.py','qualify.py','failover.py',
     'infra/fixture','console.cjs','pin.py','package.json','package-lock.json'])];
  execFileSync('git',['diff','--exit-code','--quiet',run.head_sha,commit,'--',...files]);
  const jobs = api(base+'/jobs?per_page=100');
  if (jobs.total_count !== jobs.jobs.length) throw Error('incomplete_job_list');
  const name = offline ? `integration (${RELEASE}, ${m.accelerator})` : `qualify (${topology})`;
  const found = jobs.jobs.filter(j => j.name === name);
  if (found.length !== 1 || found[0].head_sha !== run.head_sha || found[0].conclusion !== 'success')
    throw Error('missing_successful_job: '+name);
  for (const job of jobs.jobs.filter(j=>j.conclusion !== 'success')) {
    if (!job.steps?.some(s=>s.name==='Destroy and check cloud inventory' && s.conclusion==='success'))
      throw Error('unresolved_failed_job');
    warnings.push({job:job.id,run:job.run_id,status:job.conclusion});
  }
  reports[topology] = checkReport(raw,topology,found[0],await jobLog(found[0].id));
}
const results = {};
for (const [name,target] of Object.entries({standalone:'single',ha:'ha',configuration:'ha',failover:'ha',
  retry:'ha',retirement:'ha',compatibility:'integration'}))
  results[name] = {status:'passed',reportSha256:digest(bytes(reports[target]))};
const proof = bytes({schema:1,manifestSha256:digest(JSON.stringify(m)),imageSha256:m.sha256,results,reports,warnings});
let previous = {schema:1,releases:[]};
const releases = api('releases?per_page=100');
if (releases.some(r=>r.draft)) throw Error('pending_draft');
if (releases.length) {
  const latest = api('releases/latest');
  if (!/^opnsense-\d+\.\d+\.\d+-\d+$/.test(latest.tag_name)) throw Error('invalid_previous_release');
  gh('release','download',latest.tag_name,'-p','catalogue.*','-D','previous');
  const data = read('previous/catalogue.json');
  if (!verify(null,data,key,read('previous/catalogue.sig'))) throw Error('invalid_previous_signature');
  previous = JSON.parse(data);
  if (latest.tag_name !== 'opnsense-'+previous.stable ||
      releases.some(r=>!previous.releases.some(v=>'opnsense-'+v.manifest.release===r.tag_name)))
    throw Error('catalogue_history_mismatch');
}
const next = bytes(promote(previous,raw,proof));
const summary = ['## '+RELEASE, 'Image SHA-256 `'+m.sha256+'`', 'Catalogue SHA-256 `'+digest(next)+'`',
  'External build. Plugin inventory and reproducibility unverified.',
  ...Object.entries(reports).map(([name,r])=>`- [${name}](https://github.com/${repo}/actions/runs/${r.run}/job/${r.job})`),
  ...warnings.map(r=>`- **Review required** [Other job ${r.status}, cleanup passed](https://github.com/${repo}/actions/runs/${r.run}/job/${r.job})`)];
if (process.env.GITHUB_STEP_SUMMARY) write(process.env.GITHUB_STEP_SUMMARY,summary.join('\n')+'\n');
console.log('catalogue='+digest(next));
if (process.argv[2] === 'sign') {
  if (digest(next) !== process.env.EXPECTED) throw Error('changed_after_review');
  mkdirSync('publication');
  for (const [name,data] of [['catalogue',next],['manifest',raw],['evidence',proof]]) {
    const sig = sign(null,data,process.env.CATALOGUE_ED25519);
    if (!verify(null,data,key,sig)) throw Error('wrong_signing_key');
    if (name==='catalogue') resolveRelease(data,sig,key,m);
    write('publication/'+name+'.json',data);
    write('publication/'+name+'.sig',sig);
  }
}
