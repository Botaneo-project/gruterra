import asyncio
import sqlite3
import struct
import sys
import tempfile
import types
import unittest
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'raspberry' / 'collector'))
import history_protocol as protocol


def reading(second, light=300):
    return struct.pack('<IhBI BH2x', second, 205, 0, light, 18, 52)


class FakeSensor:
    def __init__(self, fail_index=None):
        self.index = None
        self.fail_index = fail_index
        self.commands = []

    async def write_gatt_char(self, characteristic, payload, response=True):
        self.commands.append((characteristic, bytes(payload)))
        if payload[0] == 0xA1:
            self.index = payload[1] + 256 * payload[2]

    async def read_gatt_char(self, characteristic):
        if characteristic == protocol.TIME:
            return struct.pack('<I', 10000)
        if self.index is None:
            return b'\x03\x00'
        if self.index == self.fail_index:
            raise OSError('simulated interruption')
        return reading(9000 + self.index)


class HistoryProtocolTests(unittest.IsolatedAsyncioTestCase):
    async def test_storage_error_retries_failed_index(self):
        sensor = FakeSensor()
        persisted = []
        def store(entry):
            if entry['index'] == 1:
                raise sqlite3.OperationalError('simulated storage failure')
            persisted.append(entry['index'])
        with patch.object(protocol.asyncio, 'sleep', return_value=None):
            result = await protocol.lire_historique(sensor, 'fictional', on_entry=store)
            self.assertEqual(result['status'], 'partial')
            self.assertEqual(result['next_index'], 1)
            self.assertEqual([x['index'] for x in result['entries']], [0])
            sensor2 = FakeSensor()
            resumed = await protocol.lire_historique(sensor2, 'fictional', on_entry=lambda e:persisted.append(e['index']), start_index=result['next_index'])
        self.assertEqual(resumed['status'], 'complete')
        self.assertEqual(persisted, [0, 1, 2])
        self.assertTrue(all(cmd[1][0] in (0xA0, 0xA1) for cmd in sensor.commands + sensor2.commands))

    async def test_disconnect_preserves_prefix_and_resume_index(self):
        sensor = FakeSensor(fail_index=1)
        with patch.object(protocol.asyncio, 'sleep', return_value=None):
            result = await protocol.lire_historique(sensor, 'fictional')
        self.assertEqual((result['status'],result['next_index']), ('partial',1))
        self.assertEqual(result['errors'][0]['index'], 1)

    async def test_chunk_and_invalid_clock_dates(self):
        with patch.object(protocol.asyncio, 'sleep', return_value=None):
            result = await protocol.lire_historique(FakeSensor(), 'fictional', max_entries=2)
        self.assertEqual((result['status'],result['next_index']), ('chunk',2))
        self.assertIsNone(protocol.reconstruire_date_mesure(10001, result['clock_before']))
        self.assertIsNone(protocol.reconstruire_date_mesure(0, {}))


class HistoryStoreTests(unittest.TestCase):
    def test_replay_preserves_one_row_and_clock_reset_changes_epoch(self):
        dummy=types.ModuleType('collector')
        @contextmanager
        def connect(path):
            db=sqlite3.connect(path)
            try:
                with db: yield db
            finally: db.close()
        dummy.connect=connect;dummy.clock_synced=lambda: True
        with tempfile.TemporaryDirectory() as d, patch.dict(sys.modules, {'collector':dummy}):
            sys.modules.pop('history_store',None)
            import history_store
            self.addCleanup(sys.modules.pop, 'history_store', None)
            path=Path(d)/'test.sqlite'
            entry={'timestamp_capteur':9000,'raw_hex':'abcd','date_heure_utc':'2026-01-01T00:00:00+00:00','temperature':20,'humidite':18,'luminosite':0,'conductivite':52}
            state={'history_count':1,'clock_before':{'device_seconds':10000}}
            first=history_store.Import(path,'dev','sensor');first.start(state);first.entry(entry);first.finish('complete')
            second=history_store.Import(path,'dev','sensor');second.start(state);second.entry(entry);second.finish('complete')
            self.assertEqual(first.epoch,second.epoch)
            with connect(path) as db:self.assertEqual(db.execute('SELECT count(*) FROM history_measurements').fetchone()[0],1)
            third=history_store.Import(path,'dev','sensor');third.start({'history_count':1,'clock_before':{'device_seconds':50}})
            self.assertNotEqual(first.epoch,third.epoch)
            third.entry(entry);third.finish('complete')
            with connect(path) as db:self.assertEqual(db.execute('SELECT count(*) FROM history_measurements').fetchone()[0],2)

    def test_failed_commit_does_not_increment_received(self):
        dummy = types.ModuleType('collector')
        @contextmanager
        def failing_connect(path):
            db = sqlite3.connect(':memory:')
            try:
                db.executescript('''CREATE TABLE history_measurements (measurement_id TEXT,device_id TEXT,sensor_id TEXT,epoch TEXT,sensor_seconds INTEGER,raw TEXT,measured_at TEXT,time_quality TEXT,received_at TEXT,temperature_c REAL,moisture_percent INTEGER,illuminance_lux INTEGER,conductivity_us_cm INTEGER, UNIQUE(sensor_id,epoch,raw)); CREATE TABLE history_runs(run_id TEXT,received INTEGER);''')
                yield db
                raise sqlite3.OperationalError('simulated commit failure')
            finally: db.close()
        dummy.connect=failing_connect;dummy.clock_synced=lambda: True
        with patch.dict(sys.modules, {'collector':dummy}):
            sys.modules.pop('history_store',None)
            import history_store
            self.addCleanup(sys.modules.pop, 'history_store', None)
            archive=object.__new__(history_store.Import)
            archive.path='unused';archive.device='dev';archive.sensor='sensor';archive.epoch='epoch';archive.run='run';archive.received=0;archive.synced=True
            entry={'timestamp_capteur':1,'raw_hex':'00','date_heure_utc':None,'temperature':20,'humidite':18,'luminosite':0,'conductivite':52}
            with self.assertRaises(sqlite3.OperationalError):archive.entry(entry)
            self.assertEqual(archive.received,0)
