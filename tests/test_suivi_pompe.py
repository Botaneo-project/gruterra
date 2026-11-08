import unittest
from datetime import datetime,timedelta
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"_app"))
from services.suivi_pompe import assess
T=datetime(2026,10,27,10)
def r(minutes,value):return (T+timedelta(minutes=minutes),value)
class PumpTests(unittest.TestCase):
 def test_reaction_with_two_separated_readings(self):
  self.assertEqual(assess(T,T+timedelta(hours=4),[r(-30,11),r(30,14),r(70,15)])['state'],'reaction')
 def test_single_rise_does_not_claim_success(self):
  self.assertNotEqual(assess(T,T+timedelta(hours=4),[r(-30,11),r(30,20)])['state'],'reaction')
 def test_complete_flat_window(self):
  self.assertEqual(assess(T,T+timedelta(hours=4),[r(-30,11),r(30,11),r(120,11),r(210,12)])['state'],'no_reaction')
 def test_gaps_or_no_baseline_are_insufficient(self):
  self.assertEqual(assess(T,T+timedelta(hours=4),[r(30,11),r(120,11),r(210,11)])['reason'],'baseline')
  self.assertEqual(assess(T,T+timedelta(hours=4),[r(-30,11),r(30,11),r(50,11),r(210,11)])['state'],'insufficient')
 def test_single_isolated_rise_is_not_called_no_reaction(self):
  data=[r(-30,11),r(30,11),r(120,20),r(180,11),r(210,11)]
  self.assertEqual(assess(T,T+timedelta(hours=4),data)['reason'],'unconfirmed_rise')
 def test_pending_before_window_end(self):
  self.assertEqual(assess(T,T+timedelta(hours=2),[r(-30,11),r(30,11)])['state'],'pending')
 def test_conflicting_values_never_prove_absence(self):
  data=[r(-30,11),r(30,11),r(120,11),r(120,20),r(210,11)]
  self.assertEqual(assess(T,T+timedelta(hours=4),data)['state'],'insufficient')
 def test_no_false_reaction_from_duplicates(self):
  data=[r(-30,11),r(30,15),r(30,15),r(31,15)]
  self.assertNotEqual(assess(T,T+timedelta(hours=4),data)['state'],'reaction')
