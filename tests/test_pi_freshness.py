import json,sqlite3,tempfile,unittest
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'raspberry/collector'),str(ROOT/'raspberry'),str(ROOT/'_app')]
import web_status as web

class FreshnessTests(unittest.TestCase):
 def test_missing_is_not_zero(self):
  with tempfile.TemporaryDirectory() as d:
   value=web.freshness(Path(d)/'missing.db')
   self.assertFalse(value['available']);self.assertIsNone(value['pending'])
 def test_corrupt_is_unavailable(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'bad.db';p.write_text('invalid')
   self.assertFalse(web.freshness(p)['available'])
 def test_dates_and_confirmations(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'weather.db';db=sqlite3.connect(p)
   db.execute('CREATE TABLE weather_outbox_v1(row_json TEXT,confirmed INTEGER)')
   for stamp,confirmed in [('2026-10-25T10:00:00+01:00',0),('2026-10-25T09:30:00Z',1),('bad',0)]:
    db.execute('INSERT INTO weather_outbox_v1 VALUES (?,?)',(json.dumps({'retrieved_at':stamp,'observation':{'value':0,'source_time':'2026-10-24T00:00:00Z'}}),confirmed))
   db.commit();db.close();before=p.read_bytes();value=web.freshness(p)
   self.assertEqual(value['pending'],2);self.assertEqual(value['confirmed'],1)
   self.assertEqual(value['retrieved_at'],'2026-10-25T09:30:00+00:00');self.assertEqual(p.read_bytes(),before)
 def test_empty_is_available_with_zero_pending(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d)/'weather.db';db=sqlite3.connect(p);db.execute('CREATE TABLE weather_outbox_v1(row_json TEXT,confirmed INTEGER)');db.close()
   value=web.freshness(p);self.assertTrue(value['available']);self.assertEqual(value['pending'],0);self.assertIsNone(value['retrieved_at'])
if __name__=='__main__':unittest.main()
