import sys,unittest,sqlite3
from pathlib import Path
from datetime import datetime
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from services.suivi_pompe import latest_expected,save_profile,load_profile,valid_local_time
class ConfigTests(unittest.TestCase):
 def setUp(self):
  self.db=sqlite3.connect(':memory:');self.addCleanup(self.db.close)
  self.db.execute('CREATE TABLE capteurs (id INTEGER,plante_id INTEGER,actif INTEGER)');self.db.execute('INSERT INTO capteurs VALUES(7,1,1)');self.db.commit()
 def test_no_implicit_configuration(self):
  self.assertEqual(load_profile(self.db,1),{'enabled':False})
  self.assertIsNone(self.db.execute("SELECT name FROM sqlite_master WHERE name='pump_schedule_v1'").fetchone())
 def test_explicit_configuration_and_disable(self):
  v={'enabled':True,'first':'2026-10-27T10:30','interval_days':6,'sensor_id':7}
  self.assertEqual(save_profile(self.db,1,v),v);self.assertEqual(load_profile(self.db,1),v)
  self.assertEqual(latest_expected(datetime.fromisoformat(v['first']),6,datetime(2026,11,3,10)),datetime(2026,11,2,10,30))
  save_profile(self.db,1,{'enabled':False});saved=load_profile(self.db,1);self.assertFalse(saved['enabled']);self.assertEqual(saved['first'],v['first'])
 def test_wrong_sensor_and_incomplete_configuration(self):
  for v in ({'enabled':True,'first':'2026-10-27T10:30','interval_days':6,'sensor_id':8},{'enabled':True,'first':'2026-10-27T10:30','interval_days':None,'sensor_id':7}):
   with self.assertRaises(ValueError):save_profile(self.db,1,v)
 def test_enabled_without_known_time_does_not_guess_event(self):
  from services.suivi_pompe import evaluate_profile
  from types import SimpleNamespace
  v={'enabled':True,'first':None,'interval_days':6,'sensor_id':7}
  save_profile(self.db,1,v);self.assertEqual(load_profile(self.db,1),v)
  class KeepOpen:
   def execute(inner,*args):return self.db.execute(*args)
   def close(inner):pass
  api=SimpleNamespace(get_connection=lambda:KeepOpen(),get_mesures_capteur=lambda *a,**k:[])
  self.assertEqual(evaluate_profile(api,1,datetime(2026,11,4,12))['state'],'schedule_unknown')
 def test_dst_ambiguous_or_nonexistent_is_rejected(self):
  self.assertFalse(valid_local_time(datetime(2026,10,25,2,30)));self.assertFalse(valid_local_time(datetime(2026,3,29,2,30)))
 def test_evaluation_excludes_test_flags_and_other_sensors(self):
  import json
  from services.suivi_pompe import evaluate_profile
  from types import SimpleNamespace
  from unittest.mock import Mock
  v={'enabled':True,'first':'2026-10-27T10:30','interval_days':6,'sensor_id':7}
  save_profile(self.db,1,v)
  def row(date,value,sensor=7,raw=None):return (1,date,20,value,10,0,raw,sensor)
  data=[row('2026-10-27T10:00:00',11),row('2026-10-27T11:00:00',15,8),row('2026-10-27T12:00:00',15,7,json.dumps({'manual_test':True})),row('2026-10-27T14:00:00',11)]
  class KeepOpen:
   def execute(inner,*args):return self.db.execute(*args)
   def close(inner):pass
  api=SimpleNamespace(get_connection=lambda:KeepOpen(),get_mesures_capteur=Mock(return_value=data))
  self.assertEqual(evaluate_profile(api,1,datetime(2026,10,27,15))['state'],'insufficient')
 def test_reassigned_sensor_does_not_use_another_plants_data(self):
  from services.suivi_pompe import evaluate_profile
  from types import SimpleNamespace
  v={'enabled':True,'first':'2026-10-27T10:30','interval_days':6,'sensor_id':7};save_profile(self.db,1,v)
  self.db.execute('UPDATE capteurs SET plante_id=2 WHERE id=7');self.db.commit()
  class KeepOpen:
   def execute(inner,*args):return self.db.execute(*args)
   def close(inner):pass
  api=SimpleNamespace(get_connection=lambda:KeepOpen())
  self.assertEqual(evaluate_profile(api,1,datetime(2026,10,27,15))['reason'],'sensor')
 def test_confirmed_rise_is_candidate_not_recorded_watering(self):
  from services.suivi_pompe import evaluate_profile
  from types import SimpleNamespace
  v={'enabled':True,'first':None,'interval_days':6,'sensor_id':7};save_profile(self.db,1,v)
  def row(date,value):return (1,date,20,value,10,0,None,7)
  rows=[row('2026-10-27T09:40:00',11),row('2026-10-27T10:31:00',46),row('2026-10-27T11:40:00',45)]
  class KeepOpen:
   def execute(inner,*args):return self.db.execute(*args)
   def close(inner):pass
  api=SimpleNamespace(get_connection=lambda:KeepOpen(),get_mesures_capteur=lambda *a,**k:rows)
  result=evaluate_profile(api,1,datetime(2026,10,28,12))
  self.assertEqual(result['state'],'observed_candidate');self.assertEqual(str(result['indicative_date']),'2026-11-02')
  self.assertIsNone(self.db.execute("SELECT name FROM sqlite_master WHERE name='arrosages'").fetchone())
