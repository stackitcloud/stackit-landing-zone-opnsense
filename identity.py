"""Short-lived credentials for the reviewed github-hosted GitHub job."""
from contextlib import contextmanager
import json
import os
import urllib.parse
import urllib.request
from uuid import UUID


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def binding(topology):
    if os.environ.get('GITHUB_ACTIONS') != 'true':
        return None
    if (os.environ.get('RUNNER_ENVIRONMENT') != 'github-hosted'
            or os.environ.get('GITHUB_REF') != 'refs/heads/main'
            or os.environ.get('GITHUB_EVENT_NAME') != 'workflow_dispatch'
            or os.environ.get('LAB_TOPOLOGY') != topology
            or os.environ.get('STACKIT_SERVICE_ACCOUNT_KEY_PATH')):
        raise RuntimeError('invalid runner binding')
    return str(UUID(os.environ['LAB_PROJECT_ID']))


def request(req, field):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirect())
    try:
        with opener.open(req, timeout=20) as response:
            value = json.loads(response.read(65536))[field]
            if isinstance(value, str) and value and not any(c.isspace() for c in value):
                return value
    except (OSError, ValueError, KeyError, TypeError):
        pass
    raise RuntimeError('identity exchange failed') from None


def assertion():
    url = os.environ['ACTIONS_ID_TOKEN_REQUEST_URL']
    parsed = urllib.parse.urlsplit(url)
    if parsed.scheme != 'https' or not (parsed.hostname or '').endswith('.actions.githubusercontent.com'):
        raise RuntimeError('unexpected GitHub issuer endpoint')
    query = urllib.parse.parse_qs(parsed.query)
    query['audience'] = ['sts.accounts.stackit.cloud']
    url = parsed._replace(query=urllib.parse.urlencode(query, doseq=True)).geturl()
    return request(urllib.request.Request(url, headers={
        'Authorization': 'Bearer ' + os.environ['ACTIONS_ID_TOKEN_REQUEST_TOKEN']
    }), 'value')


def access_token():
    data = urllib.parse.urlencode({
        'grant_type': 'client_credentials',
        'client_assertion_type': 'urn:schwarz:params:oauth:client-assertion-type:workload-jwt',
        'client_id': os.environ['STACKIT_SERVICE_ACCOUNT_EMAIL'],
        'client_assertion': assertion(),
    }).encode()
    return request(urllib.request.Request('https://accounts.stackit.cloud/oauth/v2/token', data=data),
                   'access_token').encode()


@contextmanager
def credentials(project):
    if not project:
        yield {'STACKIT_SERVICE_ACCOUNT_KEY_PATH': os.environ['STACKIT_SERVICE_ACCOUNT_KEY_PATH']}
        return
    # The provider plugin reopens the token through the operator process procfs entry.
    fd = os.memfd_create('oidc')
    try:
        os.write(fd, assertion().encode())
        os.lseek(fd, 0, os.SEEK_SET)
        yield {'STACKIT_USE_OIDC': 'true',
               'STACKIT_SERVICE_ACCOUNT_EMAIL': os.environ['STACKIT_SERVICE_ACCOUNT_EMAIL'],
               'STACKIT_FEDERATED_TOKEN_FILE': f'/proc/{os.getpid()}/fd/{fd}'}
    finally:
        os.close(fd)
