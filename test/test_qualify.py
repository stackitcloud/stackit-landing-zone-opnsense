import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

import qualify


class Qualification(unittest.TestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.work = Path(directory.name)
        self.actions = []

    def tofu(self, topology, phase):
        self.actions.append(phase)
        if phase == 'apply':
            (self.work / 'terraform.tfstate').touch()
            (self.work / 'fixture.json').write_text(json.dumps({'project': 'lab'}))

    @patch.dict('os.environ', {'GITHUB_ACTIONS': 'false'})
    def run_lab(self, failure=None):
        def command(args, **kwargs):
            action = args[-1] if args[0] == qualify.sys.executable else args[0]
            self.actions.append(action)
            if action == failure:
                raise RuntimeError('failed check')
            return qualify.subprocess.CompletedProcess(args, 0, stdout=b'test')

        with patch.object(qualify.fixture, 'run', self.tofu), patch.object(qualify.subprocess, 'run', command):
            qualify.qualify('ha', self.work, 'pins', 'token')

    def test_existing_state(self):
        (self.work / 'terraform.tfstate').touch()
        with self.assertRaisesRegex(RuntimeError, 'existing run'):
            self.run_lab()
        self.assertEqual(self.actions, [])

    def test_failed_election(self):
        with self.assertRaisesRegex(RuntimeError, 'failed check'):
            self.run_lab('configure')
        self.assertEqual(self.actions[-2:], ['configure', 'destroy'])
        self.assertNotIn('token', self.actions)

    def test_pin_failure(self):
        with self.assertRaisesRegex(RuntimeError, 'failed check'):
            self.run_lab('pins')
        self.assertEqual(self.actions, ['plan', 'apply', 'check', 'pins', 'destroy'])

    def test_complete(self):
        self.run_lab()
        self.assertEqual(self.actions, ['plan', 'apply', 'check', 'pins', 'initialize',
                         'backup', 'configure', 'token', 'lab', 'policy', 'verify', 'destroy'])
