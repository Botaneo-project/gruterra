import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from unittest.mock import Mock
from netatmo_history_core import sync_known_station, STEP


class LongInterruptionTests(unittest.TestCase):
    def test_interrupted_second_batch_can_resume_without_duplicate(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'observations.sqlite3'
            with closing(sqlite3.connect(path)) as db:
                db.executescript('''
                  CREATE TABLE export_observations(home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL);
                  INSERT INTO export_observations VALUES ('Home','Room',1800,'a',20,60);
                  CREATE TABLE plant_environment_links_v1(plant_id INTEGER,plant_name TEXT,home TEXT,station TEXT);
                  INSERT INTO plant_environment_links_v1 VALUES (1,'Plant','Home','Room');
                ''')
                db.commit()
            api = Mock(); api.charger_configuration.return_value={'access_token':'fictional'}
            station = [{'nom':'Home (Room)','id':'fictional'}]
            now = STEP * 1100
            def answer(*args, **kwargs):
                begin = kwargs['params']['date_begin']
                response = Mock(status_code=200)
                response.json.return_value={'status':'ok','body':{str(begin):[20,60]}}
                return response
            first = Mock(side_effect=[answer('url',params={'date_begin':1800}), OSError('offline')])
            result = sync_known_station(path,api,station,now,first)
            self.assertEqual(result['status'],'unavailable')
            self.assertEqual(result['added'],1)
            resumed = Mock(side_effect=answer)
            result = sync_known_station(path,api,station,now,resumed)
            self.assertEqual(result['status'],'ok')
            self.assertGreaterEqual(resumed.call_count,2)
            with closing(sqlite3.connect(path)) as db:
                stamps = [r[0] for r in db.execute('SELECT timestamp_utc FROM api_weather_30m_v1')]
            self.assertEqual(len(stamps),len(set(stamps)))
            self.assertIn(1800,stamps)

    def test_auth_failure_does_not_write_data(self):
        with tempfile.TemporaryDirectory() as directory:
            path=Path(directory)/'observations.sqlite3'
            with closing(sqlite3.connect(path)) as db:
                db.executescript('''CREATE TABLE export_observations(home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL);
                 INSERT INTO export_observations VALUES ('Home','Room',1800,'a',20,60);
                 CREATE TABLE plant_environment_links_v1(plant_id INTEGER,plant_name TEXT,home TEXT,station TEXT);
                 INSERT INTO plant_environment_links_v1 VALUES (1,'Plant','Home','Room');''')
                db.commit()
            api=Mock();api.charger_configuration.return_value={'access_token':'fictional'}
            result=sync_known_station(path,api,[{'nom':'Home (Room)','id':'fictional'}],7200,Mock(return_value=Mock(status_code=401)))
            self.assertEqual(result,{'status':'auth_required','added':0})
            with closing(sqlite3.connect(path)) as db:
                self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='api_weather_30m_v1'").fetchone())
