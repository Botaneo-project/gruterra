import sys,unittest
from pathlib import Path
from datetime import datetime,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from services.suivi_arrosage_alertes import retour_durable
from light_schedule import recent_light_comparison
class NewAnalysisTests(unittest.TestCase):
 def test_sustained_requires_time_and_distinct_hours(self):
  start=datetime(2026,10,20,12); baseline=(start,16);peak=(start+timedelta(hours=1),20)
  points=[peak]+[(start+timedelta(hours=h),16) for h in (2,4,6,8)]
  obs={'soil_before':baseline,'peak':peak,'soil_points':points,'conflicts':0}
  self.assertEqual(retour_durable(obs,start+timedelta(hours=9))['state'],'sustained')
  obs['soil_points']=points[:3];self.assertEqual(retour_durable(obs,start+timedelta(hours=9))['state'],'insufficient_return')
 def test_one_low_then_high_is_not_sustained(self):
  now=datetime(2026,10,21); baseline=(now-timedelta(days=1),16);peak=(now-timedelta(hours=12),20)
  o={'soil_before':baseline,'peak':peak,'soil_points':[peak,(now-timedelta(hours=1),16),(now,18)],'conflicts':0}
  self.assertEqual(retour_durable(o,now)['state'],'above')
  o['conflicts']=1;self.assertEqual(retour_durable(o,now)['state'],'above')
  o['soil_points']=[peak,(now-timedelta(hours=1),16),(now,16)];self.assertEqual(retour_durable(o,now)['state'],'insufficient_return')
 def test_large_gap_and_stale_readings_cannot_prove_return(self):
  start=datetime(2026,10,20);baseline=(start,16);peak=(start+timedelta(hours=1),20)
  o={'soil_before':baseline,'peak':peak,'soil_points':[peak]+[(start+timedelta(hours=h),16) for h in (2,4,6,16)],'conflicts':0}
  self.assertEqual(retour_durable(o,start+timedelta(hours=17))['state'],'insufficient_return')
  self.assertEqual(retour_durable(o,start+timedelta(hours=80))['state'],'insufficient')
 def test_last_24h_and_window_use_only_observed_distinct_values(self):
  pts=[{'at':'2026-10-20T09:00:00','lux':100},{'at':'2026-10-21T09:00:00','lux':0},{'at':'2026-10-21T10:00:00','lux':100},{'at':'2026-10-21T11:00:00','lux':200},{'at':'2026-10-21T12:00:00','lux':300}]
  x=recent_light_comparison(pts,{'start':'09:50','end':'15:50'})
  self.assertEqual(x['count'],4);self.assertEqual(x['mean'],150);self.assertEqual(x['window']['count'],3);self.assertEqual(x['window']['mean'],200)
  self.assertIsNone(recent_light_comparison([],None)['mean'])
