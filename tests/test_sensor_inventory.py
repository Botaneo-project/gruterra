import sys
import unittest
import sqlite3
import tempfile
from contextlib import closing
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '_app'))
from sensor_inventory import build_inventory, filter_inventory, read_inventory, snapshot, compare_snapshot


class InventoryTests(unittest.TestCase):
    def test_retired_identity_is_not_active_duplicate(self):
        rows = [(1,'old','AA-BB',1,'Plant',None,None,None,0,'2026-01-01'),
                (2,'new','aa:bb',None,None,None,None,None,1,None)]
        data = build_inventory(rows)
        self.assertFalse(any(r['duplicate_active'] for r in data))
        self.assertEqual([r['id'] for r in filter_inventory(data, 'aa-bb', 'unassigned')], [2])

    def test_multiple_active_and_missing_addresses(self):
        rows = [(1,'a','AA-BB',None,None,None,None,None,1,None),
                (2,'b','aa:bb',2,'Rosemary',None,None,None,1,None),
                (3,'c',None,None,None,None,None,None,1,None)]
        data = build_inventory(rows)
        self.assertEqual([r['id'] for r in filter_inventory(data, status='duplicates')], [1,2])
        self.assertEqual(filter_inventory(data, 'rosemary')[0]['id'], 2)

    def test_empty(self):
        self.assertEqual(build_inventory([]), [])

    def test_latest_record_is_specific_to_logical_record(self):
        rows = [(1,'old','AA-BB',1,'Jade',None,None,None,0,'2026-01-01'),
                (2,'new','AA-BB',2,'Rosemary',None,None,None,1,None)]
        diagnostics = [(1,'old','AA-BB','Jade',4,'2026-01-01',0,None,0,None),
                       (2,'new','AA-BB','Rosemary',1,'2026-02-01',0,None,0,None)]
        data = build_inventory(rows, diagnostics)
        self.assertEqual([r['last_measurement'] for r in data], ['2026-01-01','2026-02-01'])

    def test_read_only_fixture_and_dangling_plant(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'test.db'
            with closing(sqlite3.connect(path)) as conn, conn:
                conn.executescript('''CREATE TABLE plantes (id INTEGER, nom TEXT, espece TEXT, emplacement TEXT, zone TEXT);
                    CREATE TABLE capteurs (id INTEGER, nom TEXT, adresse_ble TEXT, plante_id INTEGER, actif INTEGER, date_fin TEXT);
                    CREATE TABLE mesures (id INTEGER, capteur_id INTEGER, date_heure TEXT);
                    INSERT INTO capteurs VALUES (1,'A','AA:BB',99,1,NULL);
                    INSERT INTO mesures VALUES (1,1,'2026-11-01');''')
            before = path.read_bytes()
            data = read_inventory(path)
            self.assertEqual(data[0]['last_measurement'], '2026-11-01')
            self.assertEqual(filter_inventory(data, status='unassigned'), [])
            self.assertEqual(path.read_bytes(), before)

    def test_absent_database_not_created(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'absent.db'
            with self.assertRaises(sqlite3.OperationalError):
                read_inventory(path)
            self.assertFalse(path.exists())

    def test_comparison_does_not_merge_ambiguous_active_records(self):
        rows = [(1,'A','AA-BB',None,None,None,None,None,1,None),
                (2,'B','AA-BB',None,None,None,None,None,1,None)]
        old = snapshot(build_inventory(rows[:1]))
        self.assertEqual(compare_snapshot(old, build_inventory(rows)), [('AA:BB', 'ambiguous')])

    def test_comparison_changed_added_missing(self):
        old = build_inventory([(1,'A','AA',1,'Plant',None,None,None,1,None),
                               (2,'B','BB',None,None,None,None,None,1,None)])
        new = build_inventory([(1,'A','AA',2,'New plant',None,None,None,1,None),
                               (3,'C','CC',None,None,None,None,None,1,None)])
        self.assertEqual(compare_snapshot(snapshot(old), new), [('AA','changed'),('BB','missing'),('CC','added')])

    def test_invalid_snapshot_is_rejected(self):
        with self.assertRaises(ValueError):
            compare_snapshot({'format':'other','version':1,'sensors':[]}, [])

    def test_snapshot_compare_after_sqlite_backup_restore(self):
        with tempfile.TemporaryDirectory() as directory:
            source, target = Path(directory) / 'source.db', Path(directory) / 'restored.db'
            with closing(sqlite3.connect(source)) as conn, conn:
                conn.executescript('''CREATE TABLE plantes (id INTEGER, nom TEXT, espece TEXT, emplacement TEXT, zone TEXT);
                    CREATE TABLE capteurs (id INTEGER, nom TEXT, adresse_ble TEXT, plante_id INTEGER, actif INTEGER, date_fin TEXT);
                    CREATE TABLE mesures (id INTEGER, capteur_id INTEGER, date_heure TEXT);
                    INSERT INTO plantes VALUES (1,'Jade',NULL,NULL,NULL);
                    INSERT INTO capteurs VALUES (1,'Test','AA:BB:CC:00:00:01',1,1,NULL);''')
            reference = snapshot(read_inventory(source))
            with closing(sqlite3.connect(source)) as origin, closing(sqlite3.connect(target)) as restored:
                origin.backup(restored)
            self.assertEqual(compare_snapshot(reference, read_inventory(target)), [])
            with closing(sqlite3.connect(target)) as restored, restored:
                restored.execute('UPDATE plantes SET nom=? WHERE id=1', ('Rosemary',))
            self.assertEqual(compare_snapshot(reference, read_inventory(target)), [('AA:BB:CC:00:00:01','changed')])

if __name__ == '__main__':
    unittest.main()
