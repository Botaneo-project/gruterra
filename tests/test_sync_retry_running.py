import sys
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '_app'))
import raspberry_sync as sync


class RetryRunningCollectionTests(unittest.TestCase):
    def run_case(self, batches, responses):
        operations = []
        def sender(config, operation, request=None):
            operations.append(operation)
            if operation == 'collect_now':
                return responses.pop(0)
            if operation == 'export':
                return batches.pop(0)
            raise AssertionError(operation)
        with patch.object(sync, 'import_batch', return_value=({}, {'rows': []})), \
             patch.object(sync.time, 'sleep'), \
             patch.object(sync.time, 'monotonic', return_value=0):
            result = sync.synchronize({'enabled': True, 'sensors': ['A']}, sender, 'test.db', True)
        return result, operations

    def test_retry_after_running_cycle_finishes_and_collect_new_reading(self):
        now = datetime.now(timezone.utc).isoformat()
        empty = {'pending': 0, 'rows': [], 'collection': {'running': False, 'request_pending': False, 'history': []}}
        fresh = {'pending': 1, 'rows': [{'kind': 'current', 'sensor_id': 'A', 'time_quality': 'ntp', 'measured_at': now}]}
        result, ops = self.run_case([empty, fresh], [
            {'accepted': False, 'status': 'running'}, {'accepted': True, 'status': 'pending'}])
        self.assertTrue(result['ok'])
        self.assertEqual(ops.count('collect_now'), 2)

    def test_no_retry_when_current_reading_already_confirmed(self):
        now = datetime.now(timezone.utc).isoformat()
        fresh = {'pending': 1, 'rows': [{'kind': 'current', 'sensor_id': 'A', 'time_quality': 'ntp', 'measured_at': now}],
                 'collection': {'running': False, 'request_pending': False, 'history': []}}
        result, ops = self.run_case([fresh], [{'accepted': False, 'status': 'running'}])
        self.assertTrue(result['ok'])
        self.assertEqual(ops.count('collect_now'), 1)

    def test_no_retry_when_another_request_is_already_pending(self):
        now = datetime.now(timezone.utc).isoformat()
        waiting = {'pending': 0, 'rows': [], 'collection': {'running': False, 'request_pending': True, 'history': []}}
        fresh = {'pending': 1, 'rows': [{'kind': 'current', 'sensor_id': 'A', 'time_quality': 'ntp', 'measured_at': now}]}
        result, ops = self.run_case([waiting, fresh], [{'accepted': False, 'status': 'running'}])
        self.assertTrue(result['ok'])
        self.assertEqual(ops.count('collect_now'), 1)

    def test_timeout_never_turns_old_measurement_into_success(self):
        old = {'kind': 'current', 'sensor_id': 'A', 'time_quality': 'ntp',
               'measured_at': '2020-01-01T00:00:00+00:00'}
        batch = {'pending': 1, 'rows': [old], 'collection': {'running': True, 'request_pending': False}}
        with patch.object(sync, 'import_batch', return_value=({}, {'rows': []})), \
             patch.object(sync.time, 'monotonic', side_effect=[0, 121]):
            result = sync.synchronize({'enabled': True, 'sensors': ['A']},
                lambda cfg, op, req=None: {'accepted': False, 'status': 'running'} if op == 'collect_now' else batch,
                'test.db', True)
        self.assertFalse(result['ok'])
        self.assertEqual(result['fresh_sensor_ids'], [])

    def test_disconnect_does_not_claim_success(self):
        def sender(cfg, op, req=None):
            if op == 'collect_now':
                return {'accepted': False, 'status': 'running'}
            raise ConnectionError('disconnected')
        result = sync.synchronize({'enabled': True, 'sensors': ['A']}, sender, 'test.db', True)
        self.assertFalse(result['ok'])


if __name__ == '__main__':
    unittest.main()
