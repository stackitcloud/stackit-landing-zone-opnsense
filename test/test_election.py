import json
import unittest
from unittest.mock import Mock, patch

from appliance import observe_election


class Election(unittest.TestCase):
    def observe(self, snapshots, timeout=360):
        peers = [Mock(), Mock()]
        for peer, roles in zip(peers, zip(*snapshots)):
            peer.request.side_effect = [
                json.dumps({'rows': [{'vhid': '42', 'subnet': '10.98.17.6', 'status': role}]})
                for role in roles
            ]
        with patch('appliance.time.sleep') as wait:
            result = observe_election(peers.__getitem__, timeout)
        for peer in peers:
            for call in peer.request.call_args_list:
                self.assertEqual(call.args, ('/api/diagnostics/interface/get_vip_status',))
        return result, wait.call_count

    def test_delayed(self):
        self.assertEqual(self.observe([('BACKUP', 'MASTER'), ('MASTER', 'BACKUP')]), (True, 1))

    def test_unsafe_or_unknown(self):
        for roles in [('MASTER', 'MASTER'), ('BACKUP', 'BACKUP'), ('INIT', 'MASTER')]:
            self.assertEqual(self.observe([roles]), (False, 0))

    def test_timeout(self):
        self.assertEqual(self.observe([('BACKUP', 'MASTER')], timeout=0), (False, 0))


class Health(unittest.TestCase):
    def test_require_two_eligible_nodes(self):
        from appliance import healthy_pair
        peers = [Mock(), Mock()]
        healthy = {'demotion': '0', 'allow': '1', 'maintenancemode': False}
        for change in [{}, {'demotion': '240'}, {'demotion': None}, {'allow': '0'},
                       {'maintenancemode': True}]:
            for i, role in enumerate(['MASTER', 'BACKUP']):
                peers[i].request.return_value = json.dumps({
                    'rows': [{'vhid': '42', 'subnet': '10.98.17.6', 'status': role}],
                    'carp': {**healthy, **change} if i == 1 else healthy
                })
            if change:
                with self.assertRaises(RuntimeError):
                    healthy_pair(peers.__getitem__)
            else:
                healthy_pair(peers.__getitem__)
