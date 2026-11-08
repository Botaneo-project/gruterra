import json
from pathlib import Path
import sqlite3
import sys
import tempfile
import unittest
from contextlib import closing
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import database,ajout_capteur,sensor_test_paths,sensor_test_store


class TestSensorTransition(unittest.TestCase):
    def setUp(self):
        self.folder=tempfile.TemporaryDirectory();self.addCleanup(self.folder.cleanup)
        self.root=Path(self.folder.name);self.main=self.root/'app'/'plantes.db';self.main.parent.mkdir()
        self.patches=[patch.object(database,'DB_PATH',self.main),patch.object(database,'_SCHEMA_INITIALISE',False),patch.object(sensor_test_paths,'DATA_DIR',self.root/'test-data')]
        for p in self.patches:p.start();self.addCleanup(p.stop)
        database.initialiser_schema()
        self.plant=database.ajouter_plante('Fictional','Test')
        self.address='AA:BB:CC:DD:EE:FF'
        self.sensor=database.ajouter_capteur('Fictional',self.address,None)

    def test_pc_observation_visible_once_then_plant_assignment_preserves_it(self):
        database.enregistrer_mesure(self.sensor,'2020-01-01T12:00:00',20,10,150,0,'001122')
        target=sensor_test_paths.archive_path(self.address)
        first=sensor_test_store.refresh(self.main,target,self.address)
        second=sensor_test_store.refresh(self.main,target,self.address)
        self.assertEqual((first['total'],second['added']),(1,0))
        new=ajout_capteur.associer_en_attente(self.sensor,self.plant)
        self.assertNotEqual(new,self.sensor)
        with closing(sqlite3.connect(self.main)) as db:
            self.assertEqual(db.execute('SELECT plante_id,actif FROM capteurs WHERE id=?',(self.sensor,)).fetchone(),(None,0))
            self.assertEqual(db.execute('SELECT plante_id,actif FROM capteurs WHERE id=?',(new,)).fetchone(),(self.plant,1))
            self.assertEqual(db.execute('SELECT count(*) FROM mesures WHERE capteur_id=?',(self.sensor,)).fetchone()[0],1)
            self.assertEqual(db.execute('SELECT count(*) FROM mesures WHERE capteur_id=?',(new,)).fetchone()[0],0)
        self.assertEqual(sensor_test_store.refresh(self.main,target,self.address)['status'],'frozen_assigned')

    def test_association_creates_archive_even_if_test_was_never_opened(self):
        database.enregistrer_mesure(self.sensor,'2020-01-01T12:00:00',20,10,150,0,'001122')
        target=sensor_test_paths.archive_path(self.address)
        self.assertFalse(target.exists())
        ajout_capteur.associer_en_attente(self.sensor,self.plant)
        with closing(sqlite3.connect(target)) as db:
            self.assertEqual(db.execute('SELECT count(*) FROM mesures').fetchone()[0],1)

    def test_archive_failure_aborts_assignment(self):
        database.enregistrer_mesure(self.sensor,'2020-01-01T12:00:00',20,10,150,0,'001122')
        with patch.object(sensor_test_store,'refresh',side_effect=OSError('fictional')):
            with self.assertRaises(OSError):ajout_capteur.associer_en_attente(self.sensor,self.plant)
        with closing(sqlite3.connect(self.main)) as db:
            self.assertEqual(db.execute('SELECT plante_id,actif FROM capteurs WHERE id=?',(self.sensor,)).fetchone(),(None,1))


if __name__=='__main__':unittest.main()
