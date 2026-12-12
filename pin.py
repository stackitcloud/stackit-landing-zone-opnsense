#!/usr/bin/python3
"""Verify the fresh appliance TLS certificate over its STACKIT console."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import ipaddress
import json
import os
from pathlib import Path
import re
import ssl
import subprocess
import sys
import time
from uuid import UUID

import requests
from fixture import require, ROOT


def pin(index):
    server = UUID(data['servers'][index])
    url = f'https://iaas.api.stackit.cloud/v2/projects/{project}/regions/eu01/servers/{server}'

    def get(path):
        response = requests.get(url + path, headers=headers, allow_redirects=False, timeout=30)
        require(response.status_code == 200, 'server console lookup failed')
        return response.json()

    vm = get('')
    require(vm['id'] == str(server) and vm['name'] == f'opnsense-qualification-{topology}-{index}'
            and vm['status'] == 'ACTIVE', 'unexpected test server')
    ip = str(ipaddress.IPv4Address(data['public_ips'][index]))
    for _ in range(60):
        try:
            pem = ssl.get_server_certificate((ip, 443), timeout=5)
            break
        except OSError:
            time.sleep(4)
    else:
        raise RuntimeError('HTTPS timeout')
    time.sleep(10)
    variables = (ROOT / '.local/src/modules/connectivity/variables.tf').read_text()

    def default(name):
        block = variables.split('variable "' + name + '"')[1].split('\n}')[0]
        return re.search(r'default\s*=\s*"([^"]+)"', block)[1]

    console = get('/console')
    args = dict(url=console.get('url') or console.get('consoleUrl') or console.get('console', {}).get('url'),
                hash=hashlib.sha256(ssl.PEM_cert_to_DER_cert(pem)).hexdigest(),
                user=default('firewall_bootstrap_username'), password=default('firewall_bootstrap_password'))
    result = subprocess.run(['node', str(ROOT / 'console.cjs')], input=json.dumps(args).encode(),
                            capture_output=True, timeout=160)
    require(result.returncode == 0, 'independent TLS confirmation failed')
    name = hashlib.sha256(('https://' + ip).encode()).hexdigest() + '.pem'
    with (directory / name).open('x') as out:
        out.write(pem)
    print(topology, index, 'TLS certificate verified via console', flush=True)


if __name__ == '__main__':
    os.umask(0o077)
    topology, path, target = sys.argv[1:]
    directory = Path(target)
    data = json.loads(Path(path).read_text())
    project = UUID(data['project'])
    require(str(project) == json.loads((directory.parent / 'inputs.json').read_text())['project_id'],
            'unexpected project')
    require(len(data['servers']) == (2 if topology == 'ha' else 1), 'unexpected topology')
    headers = {'Authorization': 'Bearer ' + sys.stdin.readline().strip()}
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(pin, range(len(data['servers']))))
