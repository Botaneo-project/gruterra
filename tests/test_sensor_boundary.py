import json
import hashlib
import sqlite3
import sys
import tempfile
import unittest
from pathlib import Path
from contextlib import closing
from datetime import datetime,timezone,timedelta
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from sensor_assignment_boundary import ensure_schema,is_within_assignment
from raspberry_sync import import_batch
import importer_historique_miflora as local_import
import garden_sync
import database


class BoundaryTests(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parent)
        self.addCleanup(self.folder.cleanup)
        self.path=Path(self.folder.name)/'fictional.db'
        self.sensor='AA:BB:CC:DD:EE:FF'
        self.cfg={'device_id':'fictional','sensors':[self.sensor]}
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('CREATE TABLE capteurs(id INTEGER PRIMARY KEY,nom TEXT,adresse_ble TEXT,plante_id INTEGER,actif INTEGER,date_fin TEXT)')
            db.execute('CREATE TABLE mesures(id INTEGER PRIMARY KEY,date_heure TEXT,temperature REAL,humidite REAL,luminosite REAL,conductivite REAL,donnees_brutes TEXT,capteur_id INTEGER)')
            db.execute('INSERT INTO capteurs VALUES(1,?,?,NULL,1,NULL)',('sensor',self.sensor))
            ensure_schema(db)
        self.base=datetime.now(timezone.utc)-timedelta(hours=1)

    def assign(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('UPDATE capteurs SET plante_id=7 WHERE id=1')
            db.execute('UPDATE sensor_assignment_boundaries SET started_utc=? WHERE sensor_id=1',(self.base.isoformat(),))

    def row(self,mid,seconds,kind='history'):
        frame=bytearray(16);frame[:4]=int(1234+seconds).to_bytes(4,'little')
        frame[4:6]=(225).to_bytes(2,'little');frame[7:11]=(42).to_bytes(4,'little');frame[11]=5
        return {'device_id':'fictional','measurement_id':mid,'schema_version':1,'sensor_id':self.sensor,
                'kind':kind,'measured_at':(self.base+timedelta(seconds=seconds)).isoformat(),
                'time_quality':'ntp' if kind=='current' else 'estimated_from_sensor_clock',
                'temperature_c':22.5,'moisture_percent':5,'illuminance_lux':42,'conductivity_us_cm':0,
                'raw':frame.hex(),'sensor_seconds':1234+seconds}

    def ingest(self,row):
        return import_batch(self.path,{'version':1,'device_id':'fictional','rows':[row]},self.cfg)

    def counts(self):
        with closing(sqlite3.connect(self.path)) as db:
            return db.execute('SELECT COUNT(*) FROM mesures').fetchone()[0],db.execute('SELECT COUNT(*) FROM raspberry_receipts').fetchone()[0]

    def test_small_future_clock_skew_preserves_timestamp(self):
        self.assign()
        row=self.row('small-skew',0,'current')
        row['measured_at']=(datetime.now(timezone.utc)+timedelta(seconds=2)).isoformat()
        self.assertEqual(self.ingest(row)[0]['added'],1)
        with closing(sqlite3.connect(self.path)) as db:
            stored=json.loads(db.execute('SELECT payload FROM raspberry_receipts').fetchone()[0])
        self.assertEqual(stored['measured_at'],row['measured_at'])

    def test_large_future_clock_skew_is_rejected(self):
        self.assign()
        row=self.row('large-skew',0,'current')
        row['measured_at']=(datetime.now(timezone.utc)+timedelta(seconds=60)).isoformat()
        with self.assertRaises(ValueError):self.ingest(row)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM mesures').fetchone()[0],0)
            self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='raspberry_receipts'").fetchone())

    def test_delayed_old_history_preserved_outside_plant(self):
        self.assign();row=self.row('old',-300)
        result,ack=self.ingest(row)
        self.assertEqual(result['unassigned'],1)
        self.assertEqual(self.counts(),(0,1))
        self.assertEqual(len(ack['rows']),1)
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT disposition FROM raspberry_receipts').fetchone()[0],'unassigned')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM historique_miflora_brut').fetchone()[0],0)
        self.assertEqual(self.ingest(row)[0]['duplicates'],1)
        self.assertEqual(self.counts(),(0,1))

    def test_near_boundary_history_is_quarantined(self):
        self.assign()
        self.assertEqual(self.ingest(self.row('uncertain',119))[0]['unassigned'],1)
        self.assertEqual(self.ingest(self.row('after',121))[0]['added'],1)
        self.assertEqual(self.counts(),(1,2))

    def test_current_exactly_at_boundary_accepted(self):
        self.assign()
        self.assertEqual(self.ingest(self.row('now',0,'current'))[0]['added'],1)

    def test_old_direct_reading_is_preserved_unassigned(self):
        self.assign()
        self.assertEqual(self.ingest(self.row('oldcurrent',-1,'current'))[0]['unassigned'],1)

    def test_existing_assignment_keeps_legacy_behavior(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('DROP TRIGGER sensor_assignment_update')
            db.execute('UPDATE capteurs SET plante_id=7 WHERE id=1')
        self.assertEqual(self.ingest(self.row('legacy',-300))[0]['added'],1)

    def test_old_inactive_sensor_with_same_address_does_not_block(self):
        self.assign()
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('INSERT INTO capteurs VALUES(2,?,?,8,0,NULL)',('old',self.sensor))
        self.assertEqual(self.ingest(self.row('after',121))[0]['added'],1)

    def test_assignment_rollback_does_not_leave_boundary(self):
        with closing(sqlite3.connect(self.path)) as db:
            db.execute('BEGIN IMMEDIATE')
            db.execute('UPDATE capteurs SET plante_id=7 WHERE id=1')
            self.assertEqual(db.execute('SELECT COUNT(*) FROM sensor_assignment_boundaries').fetchone()[0],1)
            db.rollback()
            self.assertEqual(db.execute('SELECT COUNT(*) FROM sensor_assignment_boundaries').fetchone()[0],0)

    def test_ambiguous_timestamp_fails_closed(self):
        self.assign()
        with closing(sqlite3.connect(self.path)) as db:
            self.assertFalse(is_within_assignment(db,1,None,history=True))

    def test_local_history_preview_and_import_preserve_old_rows_separately(self):
        self.assign()
        entries=[]
        for seconds in (-300,121):
            row=self.row(str(seconds),seconds)
            local=(self.base+timedelta(seconds=seconds)).astimezone().replace(tzinfo=None).isoformat(timespec='seconds')
            entries.append((local,22.5,5,42,0,row['raw']))
        export={'address':self.sensor}
        with patch.object(local_import,'preparer',return_value=entries):
            preview=local_import.importer(export,self.path,appliquer=False)
            self.assertEqual((preview['a_importer'],preview['hors_affectation']),(1,1))
            saved=local_import.importer(export,self.path,appliquer=True,sauvegarder=False)
            self.assertEqual((saved['ajoutees'],saved['hors_affectation']),(1,1))
        with closing(sqlite3.connect(self.path)) as db:
            self.assertEqual(db.execute('SELECT COUNT(*) FROM mesures').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM sensor_unassigned_history').fetchone()[0],1)

    def test_raspberry_plant_assignment_records_boundary_atomically(self):
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('CREATE TABLE plantes(id INTEGER PRIMARY KEY,nom TEXT)')
        payload={'kind':'plant','plant':{'id':'fictional-plant','name':'Fictional plant','sensor':self.sensor}}
        digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
        event={'event_id':'event-1','digest':digest,'payload':payload}
        added,ack=garden_sync.import_batch(self.path,{'version':1,'device_id':'fictional','rows':[event]},self.cfg)
        self.assertEqual(added,1);self.assertEqual(len(ack['rows']),1)
        with closing(sqlite3.connect(self.path)) as db:
            sensor=db.execute('SELECT plante_id FROM capteurs WHERE id=1').fetchone()[0]
            boundary=db.execute('SELECT plant_id,started_utc FROM sensor_assignment_boundaries WHERE sensor_id=1').fetchone()
            self.assertEqual(boundary[0],sensor)
            self.assertTrue(boundary[1])

    def test_raspberry_assignment_keeps_old_unassigned_history(self):
        import sensor_test_paths
        with closing(sqlite3.connect(self.path)) as db,db:
            db.execute('CREATE TABLE plantes(id INTEGER PRIMARY KEY,nom TEXT)')
            db.execute("INSERT INTO mesures(date_heure,capteur_id) VALUES('2020-01-01T00:00:00',1)")
        payload={'kind':'plant','plant':{'id':'fictional-plant','name':'Fictional plant','sensor':self.sensor}}
        digest=hashlib.sha256(json.dumps(payload,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
        event={'event_id':'event-2','digest':digest,'payload':payload}
        with patch.object(sensor_test_paths,'DATA_DIR',Path(self.folder.name)/'test-data'):
            added,_=garden_sync.import_batch(self.path,{'version':1,'device_id':'fictional','rows':[event]},self.cfg)
            self.assertEqual(added,1)
            self.assertTrue(sensor_test_paths.archive_path(self.sensor).is_file())
        with closing(sqlite3.connect(self.path)) as db:
            self.assertIsNone(db.execute('SELECT plante_id FROM capteurs WHERE id=1').fetchone()[0])
            self.assertEqual(db.execute('SELECT actif FROM capteurs WHERE id=1').fetchone()[0],0)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM mesures WHERE capteur_id=1').fetchone()[0],1)
            self.assertEqual(db.execute('SELECT COUNT(*) FROM capteurs WHERE actif=1 AND plante_id IS NOT NULL').fetchone()[0],1)

    def test_pc_assignment_records_boundary_and_refuses_reassignment(self):
        with patch.object(database,'DB_PATH',self.path),patch.object(database,'_SCHEMA_INITIALISE',False):
            database.initialiser_schema()
            first=database.ajouter_plante('First','Fictional')
            second=database.ajouter_plante('Second','Fictional')
            database.associer_capteur_plante(1,first)
            with self.assertRaises(ValueError):database.associer_capteur_plante(1,second)
            with closing(sqlite3.connect(self.path)) as db:
                self.assertEqual(db.execute('SELECT plante_id FROM capteurs WHERE id=1').fetchone()[0],first)
                self.assertEqual(db.execute('SELECT plant_id FROM sensor_assignment_boundaries WHERE sensor_id=1').fetchone()[0],first)


if __name__=='__main__':unittest.main()
