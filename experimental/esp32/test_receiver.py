import json
import os
from contextlib import closing
from pathlib import Path
import sqlite3
import tempfile
import unittest
from unittest.mock import patch
with patch.dict(os.environ, {'GRUTERRA_ESP32_TEST_SENSOR': 'AA:BB:CC:00:00:01'}):
    import receiver
SENSOR, Conflict, store = receiver.SENSOR, receiver.Conflict, receiver.store

DEVICE = '1'*32


def sample():
    return dict(version=1, measurement_id='2'*32, device_id=DEVICE, sensor_id=SENSOR,
                source='esp32_direct_test', boot_id='3'*32, uptime_seconds=12,
                measured_at=None, time_quality='unknown', temperature_c=20,
                moisture_percent=0, illuminance_lux=0, conductivity_us_cm=0,
                raw_hex='c8000000000000000000')


class ReceiverTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.path = Path(self.temp.name)/'isolated.sqlite3'

    def save(self, doc):
        return store(self.path, json.dumps(doc, separators=(',', ':')).encode(), DEVICE)

    def test_ack_lost_replay_and_persistence(self):
        first = self.save(sample())
        self.assertEqual(first, self.save(sample()))
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute('SELECT count(*) FROM esp32_test_receipts').fetchone()[0], 1)

    def test_conflict_preserves_original(self):
        first = self.save(sample())
        doc = sample(); doc['uptime_seconds'] += 1
        with self.assertRaises(Conflict):
            self.save(doc)
        self.assertEqual(first, self.save(sample()))

    def test_foreign_device_and_sensor_refused(self):
        for key, value in [('device_id', '4'*32), ('sensor_id', 'another_sensor')]:
            doc = sample(); doc[key] = value
            with self.assertRaises(ValueError):
                self.save(doc)

    def test_empty_sensor_configuration_is_refused(self):
        doc = sample()
        doc['sensor_id'] = ''
        with patch.object(receiver, 'SENSOR', ''):
            with self.assertRaises(ValueError):
                self.save(doc)

    def test_existing_unrelated_database_is_not_modified(self):
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute('CREATE TABLE plantes (name TEXT)')
            db.execute("INSERT INTO plantes VALUES ('Jade')")
        before = self.path.read_bytes()
        with self.assertRaisesRegex(ValueError, 'dedicated_storage_required'):
            self.save(sample())
        self.assertEqual(self.path.read_bytes(), before)

    def test_zero_preserved_and_missing_refused(self):
        self.assertTrue(self.save(sample())['stored'])
        doc = sample(); doc['illuminance_lux'] = None
        with self.assertRaises(ValueError):
            self.save(doc)

    def test_raw_and_time_consistency(self):
        for key, value in [('temperature_c', 21), ('measured_at', '2026-11-07T12:00:00Z'),
                           ('uptime_seconds', True), ('temperature_c', float('nan'))]:
            doc = sample(); doc[key] = value
            with self.assertRaises(ValueError):
                self.save(doc)

    def test_failed_commit_never_acknowledged(self):
        self.save(sample())
        with closing(sqlite3.connect(self.path)) as db, db:
            db.execute("CREATE TRIGGER reject_insert BEFORE INSERT ON esp32_test_receipts BEGIN SELECT RAISE(ABORT,'test'); END")
        doc = sample(); doc['measurement_id'] = '5'*32
        with self.assertRaises(sqlite3.Error):
            self.save(doc)
        with closing(sqlite3.connect(self.path)) as db, db:
            self.assertEqual(db.execute('SELECT count(*) FROM esp32_test_receipts').fetchone()[0], 1)

    def test_unavailable_storage_no_ack(self):
        with self.assertRaises(sqlite3.Error):
            store(Path(self.temp.name)/'missing'/'db', json.dumps(sample()).encode(), DEVICE)

    def test_float32_temperature_noise_only(self):
        doc=sample(); doc['temperature_c']=20.000002
        self.assertTrue(self.save(doc)['stored'])
        doc['temperature_c']=20.01
        with self.assertRaises(ValueError):
            self.save(doc)


if __name__ == '__main__':
    unittest.main()
