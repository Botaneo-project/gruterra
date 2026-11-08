import sys,unittest,sqlite3
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from services.light_quality import configured_sensors,set_policy,split_light
class LightZeroTests(unittest.TestCase):
 def setUp(self):
  self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close)
  self.db.execute('CREATE TABLE capteurs(id INTEGER,plante_id INTEGER,actif INTEGER)');self.db.executemany('INSERT INTO capteurs VALUES(?,?,?)',[(1,1,1),(2,2,1),(3,1,0)]);self.db.commit()
 def test_default_does_not_create_table_and_preserves_zero(self):
  self.assertEqual(configured_sensors(self.db,1),set())
  self.assertIsNone(self.db.execute("SELECT name FROM sqlite_master WHERE name='light_zero_policy_v1'").fetchone())
  rows=[(10,'t',20,15,0,80,None,1)];self.assertEqual(split_light(rows,set()),(rows,[]))
 def test_filter_only_selected_sensor_light_preserves_raw_row(self):
  rows=[(10,'t',20,15,0,80,None,1),(11,'t',20,15,0,80,None,2),(12,'t',20,15,12,80,None,1)]
  set_policy(self.db,1,1,True);valid,bad=split_light(rows,configured_sensors(self.db,1))
  self.assertEqual(valid,rows[1:]);self.assertEqual(bad,[rows[0]]);self.assertEqual(rows[0][3],15)
  set_policy(self.db,1,1,False);self.assertEqual(split_light(rows,configured_sensors(self.db,1))[1],[])
 def test_wrong_or_inactive_sensor_cannot_be_changed(self):
  for sensor in (2,3,99):
   with self.assertRaises(ValueError):set_policy(self.db,1,sensor,True)
 def test_mask_only_light_and_preserve_entire_source(self):
  from services.light_quality import mask_light
  row=(10,'t',20,15,0,80,'raw',1);masked,ids=mask_light([row],{1})
  self.assertEqual(ids,[10]);self.assertEqual(masked[0],(10,'t',20,15,None,80,'raw',1));self.assertEqual(row[4],0)
 def test_suspect_light_splits_graph_and_cumulative_exposure(self):
  from datetime import datetime,timedelta
  from vue_historique import decouper_releves
  from services.analyse_lumiere import calculer_exposition_lumineuse
  t=datetime(2026,11,5,12)
  points=[(t,100),(t+timedelta(minutes=40),120)]
  self.assertEqual(len(decouper_releves(points,interruptions=[t+timedelta(minutes=20)])),2)
  rows=[(1,t.isoformat(),20,14,100,50,None,1),(2,(t+timedelta(minutes=20)).isoformat(),20,14,0,50,None,1),(3,(t+timedelta(minutes=40)).isoformat(),20,14,120,50,None,1)]
  from services.light_quality import mask_light
  masked,_=mask_light(rows,{1})
  self.assertEqual(calculer_exposition_lumineuse(masked)['duree_totale_h'],0)
 def test_evolution_summary_ignores_only_opted_in_zero(self):
  import tempfile
  from contextlib import closing
  from datetime import datetime
  from types import SimpleNamespace
  from unittest.mock import patch
  from evolutions_lumiere import lire_evolutions
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'test.sqlite'
   with closing(sqlite3.connect(path)) as db:
    db.executescript('CREATE TABLE capteurs(id INTEGER,plante_id INTEGER,actif INTEGER); CREATE TABLE mesures(id INTEGER,date_heure TEXT,temperature REAL,humidite REAL,luminosite REAL,capteur_id INTEGER);')
    db.execute('INSERT INTO capteurs VALUES(7,1,1)');db.execute("INSERT INTO mesures VALUES(1,'2026-11-04T12:00:00',20,15,0,7)");db.commit();set_policy(db,1,7,True)
   database=SimpleNamespace(get_connection=lambda:sqlite3.connect(path))
   with patch('evolutions_lumiere.analyser_evolutions',return_value=[]) as analyze:
    lire_evolutions(database,1,datetime(2026,11,5))
   row=analyze.call_args.args[0][0]
   self.assertIsNone(row[4]);self.assertEqual(row[3],15)
 def test_all_zero_rows_do_not_create_a_value_and_other_sensor_is_preserved(self):
  rows=[(1,'a',20,10,0,2,None,1),(2,'b',21,11,0,3,None,1),(3,'c',22,12,0,4,None,2)]
  valid,bad=split_light(rows,{1});self.assertEqual(len(bad),2);self.assertEqual(valid,[rows[2]])
  masked,ids=__import__('services.light_quality',fromlist=['mask_light']).mask_light(rows,{1})
  self.assertEqual([r[4] for r in masked],[None,None,0]);self.assertEqual([r[3] for r in masked],[10,11,12])
