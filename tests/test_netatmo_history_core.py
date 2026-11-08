import sqlite3
import tempfile
import unittest
from contextlib import closing
from pathlib import Path
from netatmo_history_core import HistoryError, ingest, parameters, parse_response

class HistoryTests(unittest.TestCase):
    def test_parse_zero_null_and_order(self):
        p={'status':'ok','body':{'1800':[0,0],'0':[None,60]}}
        self.assertEqual(parse_response(p,0,3600),[(0,None,60.0),(1800,0.0,0.0)])
    def test_aggregate_outside_bounds_is_ignored(self):
        self.assertEqual(parse_response({'status':'ok','body':{'0':[20,60],'1800':[21,60]}},0,1800),[(0,20.0,60.0)])
    def test_reject_bad_ranges(self):
        for value in (True,101,float('nan')):
            with self.assertRaises(HistoryError):parse_response({'status':'ok','body':{'0':[20,value]}},0,1800)
    def test_replay_and_revision_are_preserved(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.sqlite'
            rows=[(0,20.0,60.0),(1800,None,0.0)]
            self.assertEqual(ingest(path,'dev','mod',rows,10),2)
            self.assertEqual(ingest(path,'dev','mod',rows,11),0)
            self.assertEqual(ingest(path,'dev','mod',[(0,21.0,60.0)],12),1)
            with closing(sqlite3.connect(path)) as db:self.assertEqual(db.execute('select count(*) from api_weather_30m_v1').fetchone()[0],3)
    def test_limit_and_request(self):
        p=parameters('dev','mod',0,3600)
        self.assertEqual((p['date_end'],p['scale'],p['optimize']),(3599,'30min','false'))
        self.assertNotIn('module_id',parameters('dev',None,0,3600))
        with self.assertRaises(HistoryError):parameters('dev','mod',0,1800*1024)

if __name__ == '__main__': unittest.main()


class MergeTests(unittest.TestCase):
    def test_transition_and_conflicting_api_revisions(self):
        from contextlib import closing
        from netatmo_history_core import merged_pairs
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.sqlite'
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE export_observations(home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
                db.execute("INSERT INTO export_observations VALUES ('home','station',1800,'a',20,60)")
                db.commit()
            ingest(path,'dev','mod',[(1800,20,60),(3600,21,60),(5400,22,60),(7200,23,60)],1)
            ingest(path,'dev','mod',[(7200,24,60)],2)
            self.assertEqual(merged_pairs(path,'home','station','dev','mod',0,10000),[(1800,20,60),(5400,22.0,60.0)])
    def test_missing_api_table_is_safe(self):
        from contextlib import closing
        from netatmo_history_core import merged_pairs
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'test.sqlite'
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE export_observations(home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
                db.execute("INSERT INTO export_observations VALUES ('home','station',100,'a',20,60)")
                db.commit()
            self.assertEqual(merged_pairs(path,'home','station','dev','mod',0,200),[(100,20,60)])

class SyncTests(unittest.TestCase):
    def test_sync_and_replay_uses_main_station(self):
        from contextlib import closing
        from netatmo_history_core import sync_known_station, environmental_pairs
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fixture.sqlite'
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE export_observations(home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
                db.execute("INSERT INTO export_observations VALUES ('Home','Room',100,'a',20,60)")
                db.execute('CREATE TABLE plant_environment_links_v1(plant_id INTEGER,plant_name TEXT,home TEXT,station TEXT)')
                db.execute("INSERT INTO plant_environment_links_v1 VALUES (1,'Plant','Home','Room')")
                db.commit()
            response=Mock(status_code=200);response.json.return_value={'status':'ok','body':{'3700':[21,61]}}
            get=Mock(return_value=response); api=Mock();api.charger_configuration.return_value={'access_token':'fictional'}
            data=[{'nom':'Home (Room)','id':'fixture'}]
            self.assertEqual(sync_known_station(path,api,data,4000,get)['added'],1)
            self.assertEqual(sync_known_station(path,api,data,4000,get)['added'],0)
            self.assertTrue(all(call.kwargs['params']['date_begin'] % 1800 == 0 for call in get.call_args_list))
            self.assertEqual(environmental_pairs(path,'Home','Room',0,5000),[(100,20,60),(3700,21.0,61.0)])
    def test_ambiguous_station_does_not_call_api(self):
        from contextlib import closing
        from netatmo_history_core import sync_known_station
        from unittest.mock import Mock
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'fixture.sqlite'
            with closing(sqlite3.connect(path)) as db:
                db.execute('CREATE TABLE export_observations(home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
                db.execute("INSERT INTO export_observations VALUES ('Home','Room',100,'a',20,60)")
                db.execute('CREATE TABLE plant_environment_links_v1(plant_id INTEGER,plant_name TEXT,home TEXT,station TEXT)')
                db.execute("INSERT INTO plant_environment_links_v1 VALUES (1,'Plant','Home','Room')")
                db.commit()
            get=Mock(); api=Mock()
            result=sync_known_station(path,api,[{'nom':'Other','id':'fixture'}],4000,get)
            self.assertEqual(result['status'],'ambiguous');get.assert_not_called();api.charger_configuration.assert_not_called()
