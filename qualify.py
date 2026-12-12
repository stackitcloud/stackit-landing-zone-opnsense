"""One disposable live run on the trusted operator host."""
import argparse
import json
import os
from pathlib import Path
import re
import signal
import subprocess
import sys

import fixture
import identity
from fixture import ROOT, require


def verify_source(repository):
    manifest = (ROOT / 'candidates' / os.environ['CANDIDATE']).resolve()
    require(manifest.parent == ROOT / 'candidates', 'invalid candidate')
    revision = json.loads(manifest.read_bytes())['accelerator']
    require(re.fullmatch('[a-f0-9]{40}', revision), 'invalid revision')
    for name in ('connectivity/variables.tf', 'connectivity/scripts/initialize-admin.py',
                 'connectivity/scripts/configure-ha.sh', 'connectivity/scripts/appliance-tls.sh',
                 'firewall-config/scripts/sync-ha-peer.sh'):
        path = 'src/modules/' + name
        expected = subprocess.check_output(['git', '-C', repository, 'cat-file', 'blob', revision + ':' + path])
        require((ROOT / '.local' / path).read_bytes() == expected, 'accelerator mismatch: ' + path)


def qualify(topology, work, pins, token):
    require(not any((work / name).exists() for name in
                    ('terraform.tfstate', 'inputs.json', 'fixture.json', 'access.key', 'pins')),
            'existing run, inspect before retrying')
    fixture.run(topology, 'plan')
    try:
        fixture.run(topology, 'apply')
        exercise(topology, work, pins, token)
    finally:
        if (work / 'terraform.tfstate').is_file():
            fixture.run(topology, 'destroy')
        else:
            raise RuntimeError('missing apply state, inspect the test project before retrying')


def exercise(topology, work, pins, token):
    env = {'PATH': os.environ['PATH'], 'HOME': os.environ['HOME']}
    def check(mode):
        subprocess.run([sys.executable, '-c', 'from appliance import probe; import sys; probe(*sys.argv[1:])',
                        topology, mode], env=env, cwd=ROOT, timeout=900, check=True)

    federated = identity.binding(topology)
    fixture.run(topology, 'check')
    directory = work / 'pins'
    directory.mkdir(mode=0o700)
    subprocess.run([pins, topology, work / 'fixture.json', directory], env=env, timeout=900, check=True,
                   input=identity.access_token() if federated else None)
    check('initialize')
    if topology == 'ha':
        check('backup')
        check('configure')
        project = json.loads((work / 'fixture.json').read_text())['project']
        if federated:
            secret = identity.access_token()
        else:
            result = subprocess.run([token, project], env=env, timeout=60, capture_output=True, check=True)
            require(result.stdout.strip() and len(result.stdout.splitlines()) == 1, 'invalid access token')
            secret = result.stdout
        subprocess.run([sys.executable, '-c', 'from failover import test; import sys; test(sys.argv[1], sys.stdin.readline().strip())',
                        project], env=env, cwd=ROOT, input=secret, timeout=1200, check=True)
    check('policy')
    if topology == 'ha':
        check('verify')


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('topology', choices=['single', 'ha'])
    parser.add_argument('repository', type=Path)
    parser.add_argument('pins', type=Path)
    parser.add_argument('--token', type=Path)
    args = parser.parse_args()
    for hook in [args.pins] + ([args.token] if args.topology == 'ha' and not identity.binding(args.topology) else []):
        require(hook and hook.is_absolute() and hook.is_file() and os.access(hook, os.X_OK), 'missing operator hook')
    verify_source(args.repository)
    def cancel(*_):
        raise SystemExit(143)
    signal.signal(signal.SIGTERM, cancel)
    with fixture.locked(args.topology) as directory:
        qualify(args.topology, directory, args.pins, args.token)
