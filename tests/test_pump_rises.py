import unittest,sys
from pathlib import Path
from datetime import datetime,timedelta
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from services.suivi_pompe import detect_large_rises
T=datetime(2026,10,27,9,40)
def p(minutes,value):return (T+timedelta(minutes=minutes),value)
class RiseTests(unittest.TestCase):
 def test_confirmed_rise_returns_interval_not_pump_claim(self):
  x=detect_large_rises([p(0,11),p(51,46),p(53,47),p(120,45)],T+timedelta(hours=3))
  self.assertEqual(len(x),1);self.assertEqual(x[0]['baseline'],p(0,11));self.assertEqual(x[0]['first_high'],p(51,46))
 def test_lone_spike_and_missing_time_not_candidates(self):
  self.assertEqual(detect_large_rises([p(0,11),p(51,46),p(90,11)],T+timedelta(hours=3)),[])
  self.assertEqual(detect_large_rises([p(0,11),p(300,46),p(340,45)],T+timedelta(hours=8)),[])
 def test_bad_zero_and_conflict_are_not_candidates(self):
  self.assertEqual(detect_large_rises([p(0,0),p(1,18),p(60,18)],T+timedelta(hours=3)),[])
  self.assertEqual(detect_large_rises([p(0,11),p(51,46),p(60,18),p(60,20),p(120,45)],T+timedelta(hours=3)),[])
 def test_independent_rises_next_day_are_not_hidden(self):
  seq=[p(0,4),p(40,11),p(100,10),p(1200,11),p(1251,46),p(1320,45)]
  self.assertEqual(len(detect_large_rises(seq,T+timedelta(hours=24))),2)
 def test_same_event_does_not_become_multiple_candidates(self):
  self.assertEqual(len(detect_large_rises([p(0,11),p(51,20),p(100,25),p(160,28),p(200,29)],T+timedelta(hours=5))),1)
