import json,sqlite3,tempfile,unittest,sys
from pathlib import Path
from contextlib import closing
ROOT=Path(__file__).resolve().parents[1]
if (ROOT/'raspberry').exists():sys.path[:0]=[str(ROOT/'raspberry'),str(ROOT/'raspberry/collector'),str(ROOT/'_app')]
import sync_export as sensor
import weather_outbox as weather
import weather_protocol as protocol
from web_status import last_transfer

class ReceiptTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.path=Path(self.tmp.name)/'test.db'
 def sensor_db(self):
  db=sqlite3.connect(self.path);db.row_factory=sqlite3.Row
  db.execute('CREATE TABLE measurements(measurement_id TEXT,device_id TEXT,sync_state TEXT)')
  db.execute("INSERT INTO measurements VALUES ('one','test','pending')");db.commit()
  item=sensor.payload(db.execute('SELECT * FROM measurements').fetchone(),'current')
  return db,{'device_id':'test','rows':[{'kind':'current','measurement_id':'one','digest':sensor.digest(item)}]}
 def test_sensor_success_and_replay(self):
  db,ack=self.sensor_db()
  with closing(db):
   sensor.acknowledge(db,'test',ack);first=last_transfer(self.path)
   self.assertEqual(first['count'],1);self.assertTrue(first['at'])
   sensor.acknowledge(db,'test',ack);self.assertEqual(last_transfer(self.path),first)
 def test_sensor_invalid_batch_rolls_back(self):
  db,ack=self.sensor_db();ack['rows'].append({**ack['rows'][0],'digest':'bad'})
  with closing(db):
   with self.assertRaises(ValueError):sensor.acknowledge(db,'test',ack)
   self.assertIsNone(last_transfer(self.path));self.assertEqual(db.execute('SELECT sync_state FROM measurements').fetchone()[0],'pending')
 def test_empty_ack_does_not_create_date(self):
  db,ack=self.sensor_db()
  with closing(db):sensor.acknowledge(db,'test',{'device_id':'test','rows':[]})
  self.assertIsNone(last_transfer(self.path))
 def test_legacy_confirmed_is_not_redated(self):
  db,ack=self.sensor_db()
  with closing(db):
   db.execute("UPDATE measurements SET sync_state='confirmed'");db.commit();sensor.acknowledge(db,'test',ack)
  self.assertIsNone(last_transfer(self.path))
 def weather_ack(self):
  sample=ROOT/'EXEMPLE_METEO_LOT_V1.json'
  row=json.loads(sample.read_text(encoding='utf-8'))['rows'][0]
  weather.enqueue(self.path,'test',[row])
  return dict(protocol=protocol.PROTOCOL,protocol_version=1,device_id='test',rows=[{k:row[k] for k in ('observation_id','revision_hash')}])
 def test_weather_success_replay_empty(self):
  ack=self.weather_ack();weather.acknowledge(self.path,'test',ack);first=last_transfer(self.path)
  self.assertEqual(first['count'],1)
  weather.acknowledge(self.path,'test',ack);weather.acknowledge(self.path,'test',{**ack,'rows':[]})
  self.assertEqual(last_transfer(self.path),first)
 def test_weather_invalid_ack_no_timestamp(self):
  ack=self.weather_ack();ack['rows'].append({**ack['rows'][0],'revision_hash':'0'*64})
  with self.assertRaises(ValueError):weather.acknowledge(self.path,'test',ack)
  self.assertIsNone(last_transfer(self.path));self.assertEqual(weather.export_batch(self.path,'test')['pending'],1)
 def test_receipt_write_failure_rolls_back_confirmation(self):
  ack=self.weather_ack()
  with closing(sqlite3.connect(self.path)) as db:
   db.execute('CREATE TABLE sync_receipt_status(singleton INTEGER PRIMARY KEY, confirmed_at TEXT,count INTEGER)')
   db.execute("CREATE TRIGGER reject_receipt BEFORE INSERT ON sync_receipt_status BEGIN SELECT RAISE(ABORT,'test'); END");db.commit()
  with self.assertRaises(sqlite3.IntegrityError):weather.acknowledge(self.path,'test',ack)
  self.assertIsNone(last_transfer(self.path));self.assertEqual(weather.export_batch(self.path,'test')['pending'],1)
if __name__=='__main__':unittest.main()
