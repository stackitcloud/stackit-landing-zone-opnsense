"""Stop only the primary from the current HA test and restore it even on a failed check."""
import json
import os
import subprocess
import sys
import time
from uuid import UUID
import requests

from fixture import ROOT, require, locked


def test(project, token):
    path = ROOT/'.local/ha'
    ids = json.loads((path/'fixture.json').read_text())
    require(len(ids['servers']) == 2 and ids['project'] == str(UUID(project)) ==
            json.loads((path/'inputs.json').read_text())['project_id'], 'unexpected target')
    server = str(UUID(ids['servers'][0]))
    endpoint = f'https://iaas.api.stackit.cloud/v2/projects/{project}/regions/eu01/servers/{server}'
    headers = {'Authorization': 'Bearer '+token}

    def status():
        r = requests.get(endpoint, headers=headers, allow_redirects=False, timeout=15)
        require(r.status_code == 200, 'server lookup failed')
        vm = r.json()
        require(vm['name'] == 'opnsense-qualification-ha-0' and vm['id'] == server, 'wrong primary')
        return vm['status']

    def power(action, states):
        r = requests.post(endpoint+'/'+action, headers=headers, allow_redirects=False, timeout=20)
        require(200 <= r.status_code < 300, 'power operation failed')
        for _ in range(75):
            time.sleep(2)
            if status() in states:
                print('primary',action,'confirmed',flush=True)
                return
        raise RuntimeError('power operation timeout')

    def check(mode):
        try:
            return subprocess.run(
                [sys.executable, "-c", "from appliance import probe; import sys; probe('ha', sys.argv[1])", mode],
                env={"PATH": os.environ["PATH"]}, cwd=ROOT, capture_output=True, timeout=160
            ).returncode == 0
        except subprocess.TimeoutExpired:
            return False

    require(check('verify') and status() == 'ACTIVE','primary unavailable')
    try:
        power('stop',{'INACTIVE','SHUTOFF','STOPPED'})
        require(check('takeover'),'backup did not take over')
        print('VIP takeover confirmed',flush=True)
    finally:
        if status() != 'ACTIVE':
            power('start',{'ACTIVE'})
    for _ in range(25):
        time.sleep(5)
        if check('verify'):
            print('primary MASTER, secondary BACKUP restored')
            return
    raise RuntimeError('HA recovery timeout')


if __name__ == '__main__':
    with locked("ha"):
        test(sys.argv[1], sys.stdin.readline().strip())
