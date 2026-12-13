import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import copy
from contextlib import closing
from datetime import datetime,timedelta,timezone
import json
from pathlib import Path
import sqlite3
import tempfile
import unittest
from seasonal_analysis.context import *
from seasonal_analysis.core import describe
from seasonal_analysis.cli import demo_data

A=datetime(2026,12,1,tzinfo=timezone.utc);B=A+timedelta(days=1)

class ContextTests(unittest.TestCase):
    def test_vpd_pair_formula(self):
        p,d=weather_points([(A.timestamp(),20,50,'api',None)],A,B)
        self.assertAlmostEqual(p[0]['vpd_kpa'],1.1691406,places=5)
    def test_zero_humidity_valid(self):
        p,_=weather_points([(A.timestamp(),20,0,'api',None)],A,B);self.assertGreater(p[0]['vpd_kpa'],2)
    def test_humidity_100_zero_vpd(self):
        p,_=weather_points([(A.timestamp(),20,100,'api',None)],A,B);self.assertEqual(p[0]['vpd_kpa'],0)
    def test_missing_and_invalid_pairs(self):
        rows=[(A.timestamp()+i,a,h,'api',None) for i,(a,h) in enumerate([(True,50),(20,None),(float('nan'),50),(20,101),(-81,50)])]
        p,d=weather_points(rows,A,B);self.assertFalse(p);self.assertEqual(d['invalid_or_missing_pair_instants'],5)
    def test_conflicting_revisions_rejected_even_equal_values(self):
        rows=[(A.timestamp(),20,50,'export',x) for x in ('a','b')]
        p,d=weather_points(rows,A,B);self.assertFalse(p);self.assertEqual(d['conflicting_instants'],1)
    def test_duplicate_not_extra_weight(self):
        row=(A.timestamp(),20,50,'api',None);p,d=weather_points([row]*9,A,B)
        self.assertEqual(len(p),1);self.assertEqual(d['duplicates_collapsed'],8)
    def test_conflicting_values(self):
        p,d=weather_points([(A.timestamp(),20,h,'api',None) for h in (50,60)],A,B);self.assertFalse(p)
    def test_halfopen_and_invalid_time(self):
        p,d=weather_points([(x,20,50,'api',None) for x in (True,float('inf'),A.timestamp(),B.timestamp())],A,B)
        self.assertEqual(len(p),1);self.assertEqual(d['invalid_timestamp'],2)
    def test_hour_means_equal_weight_no_fill(self):
        p=[{'at':A+timedelta(minutes=i),'v':10} for i in range(10)]+[{'at':A+timedelta(hours=2),'v':30}]
        r=bucket_summary(p,('v',));self.assertEqual(r['v'],20);self.assertEqual(r['occupied_utc_hours'],2)
    def test_dst_day_hours(self):
        p=[{'at':datetime(2026,10,25,12,tzinfo=UTC),'temperature_c':20,'humidity_pct':50,'vpd_kpa':1}]
        self.assertEqual(air_daily(p,'Europe/Paris')[0]['expected_local_day_hours'],25)
    def test_undated_schedule_never_backfilled(self):
        self.assertIsNone(lamp_state(A,{'history':[],'current':{'start':'00:00','end':'23:59'}},'UTC'))
    def test_history_change_and_halfopen(self):
        s={'history':[{'from':'2026-12-01','start':'09:00','end':'15:00'},{'from':'2026-12-02','start':'10:00','end':'16:00'}]}
        self.assertTrue(lamp_state(A+timedelta(hours=9),s,'UTC'))
        self.assertFalse(lamp_state(A+timedelta(hours=15),s,'UTC'))
        self.assertFalse(lamp_state(A+timedelta(days=1,hours=9),s,'UTC'))
    def test_overnight_profile_before_change(self):
        s={'history':[{'from':'2026-11-30','start':'22:00','end':'02:00'},{'from':'2026-12-01','start':'09:00','end':'15:00'}]}
        self.assertTrue(lamp_state(A+timedelta(hours=1),s,'UTC'))
    def test_schedule_privacy_and_validation(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'s.json';p.write_text(json.dumps({'1':{'start':'09:00','end':'15:00'},'secret':'not-exported'}))
            r=schedule_read(p,1);self.assertEqual(r['status'],'current_profile_undated');self.assertNotIn('secret',json.dumps(r))
            p.write_text('{"1":{},"1":{}}')
            with self.assertRaises(ValueError):schedule_read(p,1)
    def test_missing_weather_not_created(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'absent.db';r=weather_read(p,1,'X',A,B);self.assertEqual(r['status'],'unavailable');self.assertFalse(p.exists())
    def test_bad_optional_sources_do_not_block_soil(self):
        with tempfile.TemporaryDirectory() as d:
            db=Path(d)/'bad.db';db.write_bytes(b'not sqlite')
            schedule=Path(d)/'bad.json';schedule.write_text('{')
            before=db.read_bytes();w,s=optional_context(db,schedule,1,'X',A,B)
            self.assertEqual(w['status'],'unavailable');self.assertEqual(s['status'],'invalid_or_unreadable')
            self.assertEqual(db.read_bytes(),before)
            r=enrich(demo_data(),describe(demo_data(),A,B,B),w,s,A,B,'UTC')
            self.assertTrue(r['s0']['sensors'])
    def test_reader_ro_seam_bound_limit_and_identity(self):
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'w.db'
            with closing(sqlite3.connect(p)) as c, c:
                c.executescript('CREATE TABLE plant_environment_links_v1(plant_id,plant_name,home,station); CREATE TABLE export_observations(home,station,timestamp_utc,temperature_c,humidity_percent,revision); CREATE TABLE api_station_links_v1(home,station,device_id,module_id); CREATE TABLE api_weather_30m_v1(device_id,module_id,timestamp_utc,temperature_c,humidity_percent,fetched_at_utc);')
                c.execute('INSERT INTO plant_environment_links_v1 VALUES (1,?,?,?)',('X','home','room'))
                c.execute('INSERT INTO api_station_links_v1 VALUES (?,?,?,?)',('home','room','device','module'))
                c.execute('INSERT INTO export_observations VALUES (?,?,?,?,?,?)',('home','room',A.timestamp(),20,50,'v1'))
                for sec in (1800,3600):c.execute('INSERT INTO api_weather_30m_v1 VALUES (?,?,?,?,?,?)',('device','module',A.timestamp()+sec,21,51,B.timestamp()))
            before=p.read_bytes();r=weather_read(p,1,'X',A,B)
            self.assertEqual(len(r['rows']),2);self.assertEqual(p.read_bytes(),before)
            self.assertEqual(weather_read(p,1,'Wrong',A,B)['status'],'unavailable')
            with self.assertRaises(SourceError):weather_read(p,1,'X',A,B,limit=1)
            self.assertNotIn('device',json.dumps(r))
    def test_enrichment_immutable_missing_context(self):
        data=demo_data();report=describe(data,A,B,B);before=copy.deepcopy((data,report))
        r=enrich(data,report,{'status':'unavailable','rows':[]},{'status':'missing','history':[]},A,B,'UTC')
        self.assertEqual((data,report),before);json.dumps(r,allow_nan=False)
        self.assertEqual(r['segments'][0]['cycles'][0]['air']['points'],0)
        self.assertIsNone(r['s0']['reliability']['recommendation']['percentage'])

if __name__=='__main__':unittest.main()
