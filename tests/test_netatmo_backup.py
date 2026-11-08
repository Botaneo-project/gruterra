import sqlite3
import tempfile
import unittest
import zipfile
from pathlib import Path
from contextlib import closing
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from sauvegarde_utilisateur import creer_sauvegarde_utilisateur


class PrivateWeatherBackupTests(unittest.TestCase):
    def test_private_weather_is_saved_but_not_shared(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp); data = root / '_app' / 'data'; data.mkdir(parents=True)
            with closing(sqlite3.connect(root / '_app' / 'plantes.db')) as db:
                db.execute('CREATE TABLE fixture(id INTEGER)')
            with closing(sqlite3.connect(data / 'netatmo_interieur_export.sqlite3')) as db:
                db.execute('CREATE TABLE fixture(id INTEGER)')
            private = creer_sauvegarde_utilisateur(root, 'complete')
            shared = creer_sauvegarde_utilisateur(root, 'donnees')
            with zipfile.ZipFile(private) as archive:
                self.assertIn('_app/data/netatmo_interieur_export.sqlite3', archive.namelist())
            with zipfile.ZipFile(shared) as archive:
                self.assertNotIn('_app/data/netatmo_interieur_export.sqlite3', archive.namelist())
