import os
from pathlib import Path
import subprocess
import sys
import unittest
from unittest.mock import patch

import identity


@patch.dict(os.environ, {
    'GITHUB_ACTIONS': 'true', 'RUNNER_ENVIRONMENT': 'github-hosted',
    'GITHUB_REF': 'refs/heads/main', 'GITHUB_EVENT_NAME': 'workflow_dispatch',
    'LAB_TOPOLOGY': 'ha', 'LAB_PROJECT_ID': '11111111-1111-4111-8111-111111111111',
    'STACKIT_SERVICE_ACCOUNT_EMAIL': 'ha@example.com', 'STACKIT_SERVICE_ACCOUNT_KEY_PATH': '',
}, clear=False)
class Identity(unittest.TestCase):
    def test_isolation(self):
        self.assertEqual(identity.binding('ha'), os.environ['LAB_PROJECT_ID'])
        with self.assertRaises(RuntimeError):
            identity.binding('single')
        for field in ('GITHUB_REF', 'GITHUB_EVENT_NAME', 'STACKIT_SERVICE_ACCOUNT_KEY_PATH', 'RUNNER_ENVIRONMENT'):
            with patch.dict(os.environ, {field: 'invalid'}), self.assertRaises(RuntimeError):
                identity.binding('ha')

    @patch('identity.assertion', return_value='mock-assertion')
    def test_anonymous_file_lifetime(self, assertion):
        with identity.credentials(identity.binding('ha')) as env:
            self.assertNotIn('STACKIT_SERVICE_ACCOUNT_KEY_PATH', env)
            path = Path(env['STACKIT_FEDERATED_TOKEN_FILE'])
            self.assertEqual(subprocess.check_output([sys.executable, '-c',
                'import sys; print(open(sys.argv[1]).read())', path]), b'mock-assertion\n')
        self.assertFalse(path.exists())

    def test_reject_other_endpoint(self):
        with patch.dict(os.environ, {'ACTIONS_ID_TOKEN_REQUEST_URL': 'https://example.com/'}):
            with self.assertRaises(RuntimeError):
                identity.assertion()
