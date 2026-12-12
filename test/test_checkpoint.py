import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from cryptography.exceptions import InvalidTag
import hosted


class Checkpoint(unittest.TestCase):
    def test_isolated_restore(self):
        with tempfile.TemporaryDirectory() as name, patch.object(hosted, 'ROOT', Path(name)):
            root = Path(name)
            work = root / 'first'
            work.mkdir()
            (work / 'inputs.json').write_text('{"image_path":"old","topology":"ha"}')
            (work / 'terraform.tfstate').write_text('encrypted-state')
            (work / 'candidate.json').write_text('test-manifest')
            (work / 'access.key').write_text('never include')
            key = 'aa' * 40
            hosted.checkpoint(work, 'ha', '123', key)
            data = (root / 'checkpoint.bin').read_bytes()
            self.assertNotIn(b'encrypted-state', data)
            fresh = root / 'second'
            fresh.mkdir()
            for args in [('single', '123', key), ('ha', '124', key), ('ha', '123', 'bb' * 40)]:
                with self.assertRaises(InvalidTag):
                    hosted.checkpoint(fresh, *args, restore=True)
            self.assertEqual(list(fresh.iterdir()), [])
            hosted.checkpoint(fresh, 'ha', '123', key, True)
            self.assertEqual((fresh / 'terraform.tfstate').read_text(), 'encrypted-state')
            self.assertFalse((fresh / 'access.key').exists())
            self.assertEqual(json.loads((fresh / 'inputs.json').read_text())['image_path'],
                             str(fresh / 'firewall-image.qcow2'))
