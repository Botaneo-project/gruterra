import sys,sqlite3,tempfile,json,unittest
from pathlib import Path
from contextlib import closing
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import database,raspberry_sync

class UnassignedPiTests(unittest.TestCase):
    def test_mixed_batch_replay_and_later_assignment_preserve_original_context(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(database,'DB_PATH',Path(folder)/'fixture.db'),patch.object(database,'_SCHEMA_INITIALISE',False):
            database.initialiser_schema();plant=database.ajouter_plante('Fictional rosemary','unknown')
            assigned=database.ajouter_capteur('A','AA:BB:CC:00:00:01',plant)
            pending=database.ajouter_capteur('B','AA:BB:CC:00:00:02',None)
            with closing(database.get_connection()) as db,db:db.execute("UPDATE sensor_assignment_boundaries SET started_utc='2026-10-26T09:00:00Z' WHERE sensor_id=?",(assigned,))
            cfg={'device_id':'fictional-pi','sensors':['AA:BB:CC:00:00:01','AA:BB:CC:00:00:02']}
            def row(sensor,mid):return {'device_id':'fictional-pi','measurement_id':mid,'schema_version':1,'kind':'current','sensor_id':sensor,'measured_at':'2026-10-26T10:00:00+00:00','time_quality':'ntp','raw':'01020304','temperature_c':22,'moisture_percent':0,'illuminance_lux':10,'conductivity_us_cm':0}
            rows=[row(cfg['sensors'][0],'one'),row(cfg['sensors'][1],'two')]
            batch={'version':1,'device_id':cfg['device_id'],'rows':rows}
            counts,ack=raspberry_sync.import_batch(database.DB_PATH,batch,cfg)
            self.assertEqual((counts['added'],counts['unassigned']),(1,1));self.assertEqual(len(ack['rows']),2)
            with closing(database.get_connection()) as db:
                stored=db.execute('SELECT payload,disposition FROM raspberry_receipts WHERE measurement_id=?',('two',)).fetchone()
                self.assertEqual(json.loads(stored[0]),rows[1]);self.assertEqual(stored[1],'unassigned')
                self.assertEqual(db.execute('SELECT count(*) FROM mesures WHERE capteur_id=?',(pending,)).fetchone()[0],0)
            plant2=database.ajouter_plante('Fictional thyme','unknown');database.associer_capteur_plante(pending,plant2)
            with closing(database.get_connection()) as db,db:db.execute("UPDATE sensor_assignment_boundaries SET started_utc='2026-10-26T10:30:00Z' WHERE sensor_id=?",(pending,))
            repeated,ack2=raspberry_sync.import_batch(database.DB_PATH,batch,cfg)
            self.assertEqual(repeated['duplicates'],2);self.assertEqual(ack2,ack)
            with closing(database.get_connection()) as db:self.assertEqual(db.execute('SELECT count(*) FROM mesures WHERE capteur_id=?',(pending,)).fetchone()[0],0)
            new=row(cfg['sensors'][1],'three');new['measured_at']='2026-10-26T11:00:00+00:00'
            counts,_=raspberry_sync.import_batch(database.DB_PATH,{**batch,'rows':[new]},cfg)
            self.assertEqual(counts['added'],1)

    def test_unassigned_does_not_authorize_unknown_sensor(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(database,'DB_PATH',Path(folder)/'fixture.db'),patch.object(database,'_SCHEMA_INITIALISE',False):
            database.initialiser_schema();database.ajouter_capteur('A','AA:BB:CC:00:00:01',None)
            row={'device_id':'fictional','measurement_id':'one','schema_version':1,'kind':'current','sensor_id':'AA:BB:CC:00:00:01'}
            with self.assertRaises(ValueError):raspberry_sync.import_batch(database.DB_PATH,{'version':1,'device_id':'fictional','rows':[row]},{'device_id':'fictional','sensors':[]})
