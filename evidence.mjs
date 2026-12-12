import {candidate, digest} from './image.mjs';

export function checkReport(raw, topology, job, logs) {
  const m = candidate(raw);
  const offline = topology === 'integration';
  const expected = offline ? `integration (${m.release}, ${m.accelerator})` : `qualify (${topology})`;
  if (job.name !== expected || job.conclusion !== 'success') throw Error('job_not_passed');
  const required = offline ? ['Materialize candidate, verify consumer and run single and HA plans'] :
    ['Provision or restore for cleanup','Preserve encrypted recovery checkpoint',
     'Verify appliance and policy','Destroy and check cloud inventory'];
  for (const name of required) {
    if (!job.steps.some(s => s.name === name && s.conclusion === 'success')) throw Error('missing_step');
  }
  const lines = logs.split(/\r?\n/).map(line => line.replace(/^[\dT:.Z-]+ /,''));
  const checks = [];
  let pos = 0;
  function expect(line) {
    const index = lines.indexOf(line,pos);
    if (index < 0) throw Error('missing_check: ' + line);
    checks.push(line);
    pos = index + 1;
  }
  if (offline) {
    expect(JSON.stringify({scope:'mock-provider-plans',commit:m.accelerator,release:m.release,sha256:m.sha256}));
  } else {
    const ha = topology === 'ha';
    const count = ha ? 15 : 10;
    expect('Cloud inventory clean');
    expect(JSON.stringify({release:m.release,manifestSha256:digest(JSON.stringify(m)),sha256:m.sha256,
      checks:['size','sha256','qcow2-header']}));
    expect(topology+' create '+count);
    expect(topology+' no-op '+count);
    for (let i=0; i<(ha ? 2 : 1); i++) {
      if (!lines.includes(topology+' '+i+' TLS certificate verified via console')) throw Error('missing_tls');
      expect('{"status": "initialized", "accounts_changed": 1}');
      expect('{"status": "verified", "accounts_changed": 0}');
      expect(topology+' '+i+' login, retry and interfaces verified');
    }
    if (ha) {
      expect('backup configured');
      expect('backup configured');
      expect('primary configured');
      expect('both CARP nodes enabled without demotion');
      expect('primary stop confirmed');
      expect('VIP takeover confirmed');
      expect('primary start confirmed');
      expect('primary MASTER, secondary BACKUP restored');
    }
    expect(topology+' alias create, update and deletion verified on all nodes');
    if (ha) expect('both CARP nodes enabled without demotion');
    expect(topology+' delete '+count);
    expect(topology+' empty state verified');
    expect('Cloud inventory clean');
  }
  return {job:job.id,run:job.run_id,commit:job.head_sha,checks};
}
