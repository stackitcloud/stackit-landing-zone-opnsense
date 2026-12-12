"""Run only from a trusted checkout on a persistent lab operator host."""
import argparse
from contextlib import contextmanager
import fcntl
import ipaddress
import identity
import shutil
import json
import os
from pathlib import Path
import secrets
import subprocess
import urllib.request

ROOT = Path(__file__).resolve().parent
LAB = ROOT / ".local/lab"


def require(condition, reason):
    if not condition:
        raise RuntimeError(reason)


@contextmanager
def locked(topology):
    require(topology in ("single", "ha"), "invalid topology")
    os.umask(0o077)
    work = ROOT / ".local" / topology
    work.mkdir(parents=True, exist_ok=True)
    guard = (work / "lock").open("a")
    with guard:
        fcntl.flock(guard, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield work


def run(topology, phase):
    work = ROOT / ".local" / topology
    tofu = os.environ.get("TOFU", "tofu")
    env = {k: os.environ[k] for k in ("PATH", "HOME")}
    env.update(CHECKPOINT_DISABLE="1", TF_IN_AUTOMATION="true", TF_DATA_DIR=str(work / "data"))
    state = work / "terraform.tfstate"
    if phase in ("destroy", "check"):
        require(state.is_file(), "no active fixture state")
    key = work / "state.key"
    if not key.exists():
        require(phase == "plan" and not state.exists(), "missing state key")
        with key.open("x") as f:
            f.write(secrets.token_hex(40))

    def encryption(path):
        return ('key_provider "pbkdf2" "state" { passphrase = ' + json.dumps(path.read_text()) +
                ' }\nmethod "aes_gcm" "state" { keys = key_provider.pbkdf2.state }\n'
                'state { method = method.aes_gcm.state }\nplan { method = method.aes_gcm.state }')

    def cmd(*args, lab=False):
        directory = LAB if lab else work
        with identity.credentials(bound_project) as auth:
            result = subprocess.run(
                [tofu, *args], cwd=ROOT / 'infra' / ('lab' if lab else 'fixture'),
                env=dict(env, **auth, TF_ENCRYPTION=encryption(directory/'state.key'),
                         TF_DATA_DIR=str(directory/'data')), capture_output=True)
        if result.returncode:
            (work / (args[0]+'.err')).write_bytes(result.stderr + result.stdout)
            if bound_project:
                import re
                # Only provider diagnostics with no request headers or payloads.
                lines = result.stderr.decode(errors="replace").splitlines()
                for line in lines:
                    if line.startswith("Error:") or "Status code:" in line:
                        print(re.sub(r"[a-zA-Z0-9._/-]{32,}", "[redacted]", line[:160]), flush=True)
            raise RuntimeError('OpenTofu '  + args[0] + ' failed, inspect protected local log')
        return result.stdout

    bound_project = identity.binding(topology)
    if bound_project:
        project = bound_project
    else:
        projects = json.loads(cmd('output','-state='+str(LAB/'terraform.tfstate'),'-json','project_ids',lab=True))
        require(set(projects) == {'ha','single'} and projects['ha'] != projects['single'], 'invalid lab')
        project = projects[topology]
    print(topology, phase, project, flush=True)
    inputs = work/'inputs.json'
    image = work/'firewall-image.qcow2'
    manifest = ROOT/'candidates'/os.environ['CANDIDATE']
    require(manifest.resolve().parent == ROOT/'candidates', 'invalid manifest')
    if not inputs.exists():
        require(phase == 'plan' and not state.exists(), 'missing fixture inputs')
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open('https://api4.ipify.org',timeout=15) as response:
            ip = ipaddress.IPv4Address(response.read(64).decode().strip())
        require(ip.is_global, 'invalid test client IP')
        inputs.write_text(json.dumps(dict(project_id=project, topology=topology, image_path=str(image),
                                          client_cidr=str(ip)+'/32')))
        (work/'candidate.json').write_bytes(manifest.read_bytes())
    values = json.loads(inputs.read_text())
    require(values['project_id'] == project and values['topology'] == topology and
            values['image_path'] == str(image) and manifest.read_bytes() == (work/'candidate.json').read_bytes(),
            'fixture binding changed')
    if not image.exists():
        local = [os.environ['IMAGE_FILE']] if 'IMAGE_FILE' in os.environ else []
        subprocess.run(['node',str(ROOT/'cli.mjs'),'inspect',str(manifest),str(work),*local],
                       check=True,env={'PATH':env['PATH']})
    import hashlib
    with image.open('rb') as f:
        require(hashlib.file_digest(f,'sha256').hexdigest() == json.loads(manifest.read_bytes())['sha256'],
                'image changed')
    cmd('init','-backend=false','-input=false','-no-color','-lockfile=readonly')
    cmd('validate','-no-color')
    state_arg = '-state='+str(state)
    plan = work/'run.tfplan'
    destroy = phase == 'destroy'
    if phase != 'apply':
        cmd('plan',state_arg,'-input=false','-no-color','-out='+str(plan),'-var-file='+str(inputs),
            *(['-destroy'] if destroy else []))
    saved = json.loads(cmd('show','-json',str(plan)))
    require({k:v['value'] for k,v in saved['variables'].items()} == values, 'input mismatch')
    expected = {'stackit_image.test','stackit_network.wan','stackit_network.lan',
                'stackit_security_group.admin','stackit_security_group_rule.https'}
    for n in range(2 if topology == 'ha' else 1):
        for resource in ('network_interface.wan','network_interface.lan','public_ip.test','volume.test','server.test'):
            expected.add(f'stackit_{resource}[{n}]')
    changes = saved.get('resource_changes', [])
    action = 'delete' if destroy else 'no-op' if phase == 'check' else 'create'
    for item in changes:
        change = item['change']
        require(change['actions'] == [action] and item['address'] in expected, 'unexpected plan action')
        resource = change['before' if destroy else 'after']
        require(resource['project_id'] == project, 'other project')
        expected.remove(item['address'])
    require(destroy or not expected, 'incomplete plan')
    print(topology, action, len(changes), flush=True)
    if phase in ('apply','destroy'):
        cmd('apply',state_arg,'-input=false','-no-color',str(plan))
        if destroy:
            require(not cmd('state','list',state_arg).strip(), 'resources remain')
            print(topology,'empty state verified',flush=True)
            for name in ['fixture.json','inputs.json','run.tfplan','candidate.json','firewall-image.qcow2']:
                (work/name).unlink(missing_ok=True)
            (work/'access.key').unlink(missing_ok=True)
            if (work/'pins').exists():
                shutil.rmtree(work/'pins')
            state.replace(work/'empty.tfstate')
        else:
            (work/'fixture.json').write_bytes(cmd('output',state_arg,'-json','fixture'))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('topology',choices=['single','ha'])
    parser.add_argument('phase',choices=['plan','apply','check','destroy'])
    args = parser.parse_args()
    with locked(args.topology):
        run(args.topology,args.phase)
