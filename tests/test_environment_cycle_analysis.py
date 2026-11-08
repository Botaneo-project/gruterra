import sys
import sqlite3
import tempfile
import unittest
from contextlib import closing
from datetime import datetime,timedelta
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from environment_cycle_analysis import PARIS,comparisons,environment_window,_local


class ComparisonTests(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup)
        self.plant=Path(self.tmp.name)/'plant.sqlite3';self.weather=Path(self.tmp.name)/'weather.sqlite3'
        with closing(sqlite3.connect(self.plant)) as db,db:
            db.execute('CREATE TABLE arrosages(id INTEGER,plante_id INTEGER,date_heure TEXT,quantite_ml REAL,type TEXT,fertilisant TEXT,dosage TEXT,commentaire TEXT,type_eau TEXT,rappel_date TEXT,rappel_fait INTEGER,etat_sante TEXT)')
            db.execute('CREATE TABLE capteurs(id INTEGER,nom TEXT,plante_id INTEGER,actif INTEGER)')
            db.execute('CREATE TABLE mesures(date_heure TEXT,humidite REAL,capteur_id INTEGER)')
            db.execute("INSERT INTO capteurs VALUES(1,'fixture',1,1)")
            db.executemany('INSERT INTO arrosages VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',[
                (1,1,'2026-09-15T12:00:00',30,'normal',None,None,None,None,None,0,None),
                (2,1,'2026-09-15T12:10:00',40,'normal',None,None,None,None,None,0,None)])
            db.executemany('INSERT INTO mesures VALUES (?,?,?)',[
                ('2026-09-15T11:30:00',16,1),('2026-09-15T12:05:00',17,1),
                ('2026-09-15T13:00:00',18,1),('2026-09-20T12:00:00',17,1)])
        with closing(sqlite3.connect(self.weather)) as db,db:
            db.execute('CREATE TABLE export_observations(home TEXT,station TEXT,timestamp_utc INTEGER,revision TEXT,temperature_c REAL,humidity_percent REAL)')
            rows=[]
            for offset in list(range(-7,0))+list(range(1,8)):
                d=datetime(2026,9,15,tzinfo=PARIS)+timedelta(days=offset)
                for i in range(48):
                    rows.append(('fixture','inside',int((d+timedelta(minutes=30*i)).timestamp()),'a',24 if offset<0 else 20,50 if offset<0 else 60))
            db.executemany('INSERT INTO export_observations VALUES(?,?,?,?,?,?)',rows)

    def test_grouped_fractions_and_no_database_modification(self):
        before=(self.plant.read_bytes(),self.weather.read_bytes())
        result=comparisons(self.plant,self.weather,1,'fixture','inside')
        self.assertEqual(len(result),1)
        self.assertEqual((result[0]['volume'],result[0]['apports']),(70,2))
        self.assertEqual(result[0]['initial'][1],16)
        self.assertEqual(result[0]['last'][1],17)
        self.assertEqual(result[0]['before']['temperature'],24)
        self.assertEqual(result[0]['after']['temperature'],20)
        self.assertEqual(result[0]['before']['days'],7)
        self.assertEqual(before,(self.plant.read_bytes(),self.weather.read_bytes()))

    def test_insufficient_days_or_conflicting_revisions_are_not_overstated(self):
        with closing(sqlite3.connect(self.weather)) as db,db:
            db.execute("DELETE FROM export_observations WHERE timestamp_utc>=?",(int(datetime(2026,9,20,tzinfo=PARIS).timestamp()),))
            first=db.execute('SELECT * FROM export_observations LIMIT 1').fetchone()
            db.execute('INSERT INTO export_observations VALUES(?,?,?,?,?,?)',(*first[:3],'changed',10,10))
        result=comparisons(self.plant,self.weather,1,'fixture','inside')[0]
        self.assertIsNone(result['after']['temperature'])
        self.assertEqual(result['after']['days'],4)
        self.assertEqual(result['before']['pairs'],7*48-1)

    def test_does_not_use_other_plants_or_ambiguous_local_time(self):
        self.assertEqual(comparisons(self.plant,self.weather,999,'fixture','inside'),[])
        self.assertIsNone(_local('2026-10-25T02:30:00'))
        self.assertEqual(environment_window(self.weather,'unknown','inside',datetime(2026,9,1).date(),datetime(2026,9,8).date())['days'],0)

    def test_another_watering_stops_previous_window_and_sensors_are_not_mixed(self):
        with closing(sqlite3.connect(self.plant)) as db,db:
            db.execute('INSERT INTO arrosages VALUES (?,?,?,?,?,?,?,?,?,?,?,?)',
                       (3,1,'2026-09-18T12:00:00',10,'normal',None,None,None,None,None,0,None))
            db.execute("INSERT INTO capteurs VALUES(2,'second fixture',1,1)")
        result=comparisons(self.plant,self.weather,1,'fixture','inside')
        old=result[1]
        self.assertEqual(old['apports'],2)
        self.assertEqual(old['after']['expected_days'],2)
        self.assertIsNone(old['after']['temperature'])
        self.assertIsNone(old['sensor'])
        self.assertIsNone(old['initial'])
