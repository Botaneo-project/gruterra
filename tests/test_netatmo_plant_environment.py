import tempfile
import unittest
import sqlite3
from contextlib import closing
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from netatmo_plant_environment import stations,link,linked,unlink,daily


class EnvironmentTests(unittest.TestCase):
    def test_missing_file_does_not_create_it(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'absent.db'
            self.assertEqual(stations(p),[])
            self.assertIsNone(linked(p,1,'fixture'))
            self.assertEqual(daily(p,'a','b'),[])
            self.assertFalse(p.exists())

    def test_explicit_association_conflicts_and_zero_humidity(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'fixture.db'
            with closing(sqlite3.connect(p)) as db, db:
                db.execute('CREATE TABLE export_observations (home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
                db.executemany('INSERT INTO export_observations VALUES (?,?,?,?,?,?)',[
                    ('fictional','indoor',1791000900,'a',20,0),
                    ('fictional','indoor',1791002700,'a',22,60)])
            self.assertEqual(stations(p),[('fictional','indoor')])
            self.assertIsNone(linked(p,1,'jade'))
            link(p,1,'jade','fictional','indoor')
            self.assertEqual(linked(p,1,'jade'),('fictional','indoor'))
            self.assertIsNone(linked(p,1,'different name'))
            self.assertIsNone(linked(p,2,'rosemary'))
            self.assertTrue(unlink(p,1,'jade'))
            self.assertIsNone(linked(p,1,'jade'))
            self.assertEqual(len(daily(p,'fictional','indoor')),1)
            result=daily(p,'fictional','indoor')
            self.assertEqual(result[0]['count'],2)
            self.assertEqual(result[0]['humidity'],30)
            with closing(sqlite3.connect(p)) as db, db:
                db.execute('INSERT INTO export_observations VALUES (?,?,?,?,?,?)',('fictional','indoor',1791000900,'b',21,0))
            self.assertEqual(daily(p,'fictional','indoor')[0]['count'],1)
            with self.assertRaises(ValueError):link(p,2,'rosemary','fictional','outside')
            self.assertIsNone(linked(p,2,'rosemary'))

    def test_dense_day_is_not_truncated_by_record_count(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'dense.db'
            with closing(sqlite3.connect(p)) as db, db:
                db.execute('CREATE TABLE export_observations (home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
                db.executemany('INSERT INTO export_observations VALUES (?,?,?,?,?,?)',
                    [('home','station',1790985600+i*300,'a',20,50) for i in range(200)])
            rows=daily(p,'home','station',limit=1)
            self.assertEqual(rows[0]['count'],200)

    def test_period_does_not_fill_missing_days_with_older_data(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'gap.db'
            with closing(sqlite3.connect(p)) as db, db:
                db.execute('CREATE TABLE export_observations (home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
                db.executemany('INSERT INTO export_observations VALUES (?,?,?,?,?,?)',[
                    ('home','station',1790985600,'a',20,50),
                    ('home','station',1790985600+3*86400,'a',21,50)])
            rows=daily(p,'home','station',limit=2)
            self.assertEqual(len(rows),1)
            self.assertEqual(rows[0]['temperature'],21)
