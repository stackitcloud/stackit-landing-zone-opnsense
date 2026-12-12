"""GitHub-hosted lab phases. Never transfer raw plans, credentials or pins."""
import json
import os
from pathlib import Path
import re
import sys
import time
import urllib.request
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

import fixture
import identity
import qualify
from fixture import ROOT, require


def checkpoint(work, topology, run_id, key, restore=False):
    from base64 import b64encode, b64decode
    path = ROOT / 'checkpoint.bin'
    names = ('terraform.tfstate', 'candidate.json', 'inputs.json')
    context = f'{topology}/{run_id}'.encode()
    cipher = AESGCM(bytes.fromhex(key)[:32])
    if restore:
        raw = path.read_bytes()
        files = json.loads(cipher.decrypt(raw[:12], raw[12:], context))
        for name in names:
            content = b64decode(files[name], validate=True)
            if name == 'inputs.json':
                inputs = json.loads(content)
                inputs['image_path'] = str(work / 'firewall-image.qcow2')
                content = json.dumps(inputs).encode()
            with (work / name).open('xb') as f:
                f.write(content)
    else:
        files = {name: b64encode((work / name).read_bytes()).decode() for name in names}
        nonce = os.urandom(12)
        path.write_bytes(nonce + cipher.encrypt(nonce, json.dumps(files).encode(), context))


def inventory(project):
    token = identity.access_token().decode()
    opener = urllib.request.build_opener(identity.NoRedirect())
    for resource in ('servers', 'volumes', 'networks', 'security-groups', 'public-ips', 'images'):
        url = f'https://iaas.api.stackit.cloud/v2/projects/{project}/regions/eu01/{resource}'
        req = urllib.request.Request(url, headers={'Authorization': 'Bearer ' + token})
        with opener.open(req, timeout=30) as response:
            data = json.load(response)
        require(not data.get('nextPageToken'), 'incomplete inventory')
        items = data['items']
        if resource == 'images':
            items = [i for i in items if i.get('name', '').startswith('opnsense-qualification-')]
        elif resource == 'security-groups':
            items = [i for i in items if i.get('name') != 'default']
        require(not items, f'lab not empty: {resource}')
    print('Cloud inventory clean', flush=True)


def main(topology, phase):
    project = identity.binding(topology)
    require(project, 'missing project binding')
    with fixture.locked(topology) as work:
        state = work / 'terraform.tfstate'
        if phase in ('start', 'restore'):
            key = os.environ.pop('FIXTURE_STATE_KEY')
            require(re.fullmatch('[0-9a-f]{80}', key), 'invalid state key')
            with (work / 'state.key').open('x') as f:
                f.write(key)
            if phase == 'restore':
                checkpoint(work, topology, os.environ['RECOVER_RUN'], key, True)
                return
            inventory(project)
            fixture.run(topology, 'plan')
            try:
                fixture.run(topology, 'apply')
            finally:
                if state.is_file() and state.stat().st_size:
                    checkpoint(work, topology, os.environ['GITHUB_RUN_ID'], key)
        elif phase == 'test':
            qualify.verify_source(ROOT / 'accelerator')
            qualify.exercise(topology, work, ROOT / 'pin.py', None)
        elif phase == 'cleanup':
            if state.exists() and state.stat().st_size:
                fixture.run(topology, 'destroy')
            for attempt in range(6):
                try:
                    inventory(project)
                    break
                except RuntimeError:
                    if attempt == 5:
                        raise
                    time.sleep(10)
        else:
            raise ValueError('unknown phase')


if __name__ == '__main__':
    main(*sys.argv[1:])
