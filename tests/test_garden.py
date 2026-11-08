import json,sqlite3,tempfile,unittest,uuid,sys,os
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
if (ROOT/'raspberry').exists():sys.path[:0]=[str(ROOT/'raspberry'),str(ROOT/'raspberry/collector'),str(ROOT/'_app')]
import garden_store as pi
import garden_sync as pc

class GardenTests(unittest.TestCase):
 def setUp(self):
  self.tmp=tempfile.TemporaryDirectory();self.addCleanup(self.tmp.cleanup);self.base=Path(self.tmp.name);self.path=self.base/'pi.db';self.pc=self.base/'pc.db'
  with closing(sqlite3.connect(self.path)) as db:
   db.execute('CREATE TABLE sensor_status(sensor_id TEXT)');db.execute("INSERT INTO sensor_status VALUES ('AA')");db.commit()
  with closing(sqlite3.connect(self.pc)) as db:
   db.executescript("CREATE TABLE plantes(id INTEGER PRIMARY KEY,nom TEXT);CREATE TABLE capteurs(id INTEGER PRIMARY KEY,adresse_ble TEXT,plante_id INTEGER,actif INTEGER);INSERT INTO plantes VALUES(1,'Jade');INSERT INTO capteurs VALUES(1,'AA',1,1);")
  self.config={'device_id':'test','sensors':['AA'],'enabled':True}
 def request(self,action,**kw):return dict(event_id=str(uuid.uuid4()),action=action,**kw)
 def plant(self):
  req=self.request('plant_create',name='Jade',sensor='AA');pi.mutate(self.path,req);return req['event_id']
 def transfer(self):
  batch=pi.export(self.path,'test');count,ack=pc.import_batch(self.pc,batch,self.config);pi.acknowledge(self.path,'test',ack);return count
 def test_create_rename_care_roundtrip(self):
  plant=self.plant();self.assertEqual(self.transfer(),1)
  pi.mutate(self.path,self.request('plant_rename',plant_id=plant,name='Crassula',revision=1))
  pi.mutate(self.path,self.request('care',plant_id=plant,kind='watering',note='100 ml'))
  self.assertEqual(self.transfer(),2)
  with closing(sqlite3.connect(self.pc)) as db:
   self.assertEqual(db.execute('SELECT nom FROM plantes').fetchone()[0],'Crassula');self.assertEqual(db.execute('SELECT commentaire FROM journal_plantes').fetchone()[0],'100 ml')
  self.assertEqual(pi.state(self.path)['pending'],0)
 def test_lost_ack_replay_no_duplicate(self):
  plant=self.plant();pi.mutate(self.path,self.request('care',plant_id=plant,kind='observation',note='Healthy'))
  batch=pi.export(self.path,'test');self.assertEqual(pc.import_batch(self.pc,batch,self.config)[0],2);self.assertEqual(pc.import_batch(self.pc,batch,self.config)[0],0)
 def test_http_request_retry_idempotent(self):
  req=self.request('plant_create',name='Other',sensor='');pi.mutate(self.path,req);pi.mutate(self.path,req);self.assertEqual(len(pi.state(self.path)['plants']),1)
  with self.assertRaises(pi.Conflict):pi.mutate(self.path,{**req,'name':'Changed'})
 def test_sensor_assignment_unique(self):
  self.plant()
  with self.assertRaises(pi.Conflict):self.plant()
 def test_stale_rename(self):
  plant=self.plant()
  with self.assertRaises(pi.Conflict):pi.mutate(self.path,self.request('plant_rename',plant_id=plant,name='New',revision=0))
 def test_pc_name_conflict_preserves_both(self):
  plant=self.plant();self.transfer()
  with closing(sqlite3.connect(self.pc)) as db:db.execute("UPDATE plantes SET nom='PC edit'");db.commit()
  pi.mutate(self.path,self.request('plant_rename',plant_id=plant,name='Pi edit',revision=1))
  with self.assertRaises(pc.Conflict):self.transfer()
  self.assertEqual(pi.state(self.path)['pending'],1)
  with closing(sqlite3.connect(self.pc)) as db:self.assertEqual(db.execute('SELECT nom FROM plantes').fetchone()[0],'PC edit')
 def test_initial_mapping_conflict(self):
  pi.mutate(self.path,self.request('plant_create',name='Different',sensor='AA'))
  with self.assertRaises(pc.Conflict):self.transfer()
 def test_unpaired_plant_created_on_pc(self):
  pi.mutate(self.path,self.request('plant_create',name='Fern',sensor=''));self.transfer()
  with closing(sqlite3.connect(self.pc)) as db:self.assertEqual(db.execute('SELECT count(*) FROM plantes').fetchone()[0],2)
 def test_failed_ack_atomic(self):
  self.plant();batch=pi.export(self.path,'test');row=batch['rows'][0];ack={'device_id':'test','rows':[{'event_id':row['event_id'],'digest':row['digest']},{'event_id':'missing','digest':'bad'}]}
  with self.assertRaises(ValueError):pi.acknowledge(self.path,'test',ack)
  self.assertEqual(pi.state(self.path)['pending'],1)
 def test_invalid_care_keeps_history(self):
  plant=self.plant()
  with self.assertRaises(ValueError):pi.mutate(self.path,self.request('care',plant_id=plant,kind='bad',note='x'))
  self.assertEqual(pi.state(self.path)['care'],[])
 def test_demo_never_calls_transport(self):
  with patch.dict(os.environ,{'BOTANEO_DEMO':'1'}):self.assertEqual(pc.synchronize(self.config,self.pc,lambda *a: self.fail('network')),0)
 def test_pc_batch_failure_rolls_back_all(self):
  pi.mutate(self.path,self.request('plant_create',name='Fern',sensor=''))
  pi.mutate(self.path,self.request('plant_create',name='Conflicting name',sensor='AA'))
  with self.assertRaises(pc.Conflict):self.transfer()
  with closing(sqlite3.connect(self.pc)) as db:self.assertEqual(db.execute('SELECT count(*) FROM plantes').fetchone()[0],1)
  self.assertEqual(pi.state(self.path)['pending'],2)
if __name__=='__main__':unittest.main()
