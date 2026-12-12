"""Functional checks on fresh fixtures with independently confirmed TLS pins."""
from pathlib import Path
import hashlib
import hmac
import json
import os
import re
import runpy
import subprocess
import sys
import secrets
import time

from fixture import ROOT, require, locked


def healthy_pair(client):
    for index, expected in enumerate(('MASTER', 'BACKUP')):
        data = json.loads(client(index).request('/api/diagnostics/interface/get_vip_status'))
        roles = [row['status'] for row in data['rows']
                 if str(row.get('vhid')) == '42' and row.get('subnet') == '10.98.17.6']
        carp = data['carp']
        require(roles == [expected] and str(carp.get('demotion')) == '0'
                and str(carp.get('allow')) == '1' and carp.get('maintenancemode') is False,
                f'node {index} not ready for HA')
    print('both CARP nodes enabled without demotion', flush=True)


def observe_election(client, timeout=360):
    """Diagnose delayed elections without reconfiguring either peer."""
    peers = [client(0), client(1)]
    start = time.monotonic()
    previous = None
    while True:
        roles = []
        for peer in peers:
            status = json.loads(peer.request('/api/diagnostics/interface/get_vip_status'))
            matches = [r['status'] for r in status['rows']
                       if str(r.get('vhid')) == '42' and r.get('subnet') == '10.98.17.6']
            if len(matches) != 1 or matches[0] not in ('MASTER', 'BACKUP'):
                return False
            roles.append(matches[0])
        elapsed = time.monotonic() - start
        if roles != previous:
            print('HA roles after', int(elapsed), 'seconds:', *roles, flush=True)
            previous = roles
        if roles == ['MASTER', 'BACKUP']:
            return True
        if roles != ['BACKUP', 'MASTER'] or elapsed >= timeout:
            return False
        time.sleep(5)


def probe(topology, phase):
    work = ROOT/'.local'/topology
    fixture = json.loads((work/'fixture.json').read_text())
    require(fixture['project'] == json.loads((work/'inputs.json').read_text())['project_id'], 'wrong project')
    src = ROOT/'.local/src/modules/connectivity'
    variables = (src/'variables.tf').read_text()

    def default(name):
        block = variables.split('variable "'+name+'"')[1].split('\n}')[0]
        return re.search(r'default\s*=\s*"([^"]+)"',block)[1]

    urls = ['https://'+ip for ip in fixture['public_ips']]
    require(len(urls) == (2 if topology == 'ha' else 1), 'wrong topology')
    for url in urls:
        require((work/'pins'/(hashlib.sha256(url.encode()).hexdigest()+'.pem')).is_file(), 'missing trusted pin')
    fw = runpy.run_path(str(src/'scripts/initialize-admin.py'))
    # Independent random seed per deployment. No credentials in tfvars or state.
    seed = work/'access.key'
    if not seed.exists():
        require(phase == 'initialize','missing initialization')
        with seed.open('xb') as f:
            f.write(os.urandom(32))
    def derive(label):
        return hmac.new(seed.read_bytes(),(label+fixture['servers'][0]).encode(),hashlib.sha256).hexdigest()
    env = dict(PATH=os.environ['PATH'], STACKIT_USE_OIDC='true', OPNSENSE_PIN_DIRECTORY=str(work/'pins'),
               OPNSENSE_USERNAME=default('firewall_admin_username'), OPNSENSE_PASSWORD=derive('admin'),
               OPNSENSE_BOOTSTRAP_USERNAME=default('firewall_bootstrap_username'),
               OPNSENSE_BOOTSTRAP_PASSWORD=default('firewall_bootstrap_password'),
               VHID='42', LAN_VIP_CIDR='10.98.17.6/27', CARP_PASSWORD=derive('carp')[:24])
    os.environ.update(STACKIT_USE_OIDC='true',OPNSENSE_PIN_DIRECTORY=env['OPNSENSE_PIN_DIRECTORY'])

    def client(index):
        session = fw['Session'](urls[index])
        require(session.login(env['OPNSENSE_USERNAME'],env['OPNSENSE_PASSWORD']), 'login failed')
        return session

    if phase == 'initialize':
        for n,url in enumerate(urls):
            for _ in range(2):
                fw['initialize'](dict(env,OPNSENSE_ENDPOINT=url))
            session = client(n)
            rows = json.loads(session.request('/api/interfaces/overview/interfaces_info'))['rows']
            for device,addr in [('vtnet0','10.98.16.'),('vtnet1','10.98.17.')]:
                require(any(row.get('device')==device and any(entry.get('ipaddr','').split('/')[0]==addr+str(4+n)
                        for entry in row.get('ipv4',[])) for row in rows),'interface mismatch')
            print(topology,n,'login, retry and interfaces verified',flush=True)
        return
    if phase == 'policy':
        primary = client(0)
        name = 'qualification_' + secrets.token_hex(4)
        def sync(expected):
            primary.request('/api/firewall/alias/reconfigure',{})
            if topology == 'ha':
                subprocess.run(['bash',str(src.parent/'firewall-config/scripts/sync-ha-peer.sh'),urls[0]],
                               env=env,capture_output=True,timeout=120,check=True)
            for index in range(len(urls)):
                peer = client(index)
                rows = json.loads(peer.request('/api/firewall/alias/searchItem',{'current':1,'rowCount':-1}))['rows']
                matches = [r for r in rows if r.get('name') == name]
                require(len(matches) == int(expected is not None),'alias not synchronized')
                if expected:
                    require(expected in str(matches[0].get('content')), 'wrong alias content')
        def save(action,address):
            return json.loads(primary.request('/api/firewall/alias/'+action,
                {'alias':{'enabled':'1','type':'host','name':name,'content':address}}))
        result = save('addItem','192.0.2.173')
        identifier = result.get('uuid','')
        require(result.get('result')=='saved' and re.fullmatch('[a-fA-F0-9-]{36}',identifier),'alias create failed')
        try:
            sync('192.0.2.173')
            require(save('setItem/'+identifier,'192.0.2.174').get('result')=='saved','alias update failed')
            sync('192.0.2.174')
        finally:
            primary.request('/api/firewall/alias/delItem/'+identifier,{})
            sync(None)
        print(topology,'alias create, update and deletion verified on all nodes')
        return
    require(topology=='ha','requires pair')
    if phase == 'takeover':
        peer = client(1)
        for _ in range(30):
            rows = json.loads(peer.request('/api/diagnostics/interface/get_vip_status'))['rows']
            if any(row.get('status')=='MASTER' and str(row.get('vhid'))=='42' and row.get('subnet')=='10.98.17.6' for row in rows):
                print('backup took over',flush=True)
                return
            time.sleep(2)
        raise RuntimeError('takeover timeout')
    if phase in ('backup','configure'):
        for node,role,peer in [(1,'backup',0),(0,'primary',1)]:
            address = '10.98.17.'+str(4+peer)
            current = dict(env,PEER_LAN_IP=address,SYNC_TO_ENDPOINT='https://'+address)
            result = subprocess.run(['bash',str(src/'scripts/configure-ha.sh'),urls[node],role],
                                    env=current,capture_output=True,timeout=240)
            if result.returncode:
                (work/'configure.err').write_bytes(result.stdout+result.stderr)
                if (role == 'primary' and result.returncode == 1
                        and b"expected MASTER for role primary" in result.stderr
                        and observe_election(client)):
                    raise RuntimeError('primary election recovered after the Accelerator deadline')
                raise RuntimeError(role+' configuration failed')
            print(role,'configured',flush=True)
            if phase == 'backup':
                return
    fw['verify_carp_pair'](dict(env,OPNSENSE_ENDPOINT=urls[0],OPNSENSE_BACKUP_ENDPOINT=urls[1]))
    healthy_pair(client)


if __name__ == '__main__':
    os.umask(0o077)
    require(sys.argv[1] in ('single','ha') and sys.argv[2] in ('policy','initialize','backup','configure','takeover','verify'), 'invalid check')
    with locked(sys.argv[1]):
        probe(*sys.argv[1:])
