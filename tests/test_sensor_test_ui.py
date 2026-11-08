import os
from pathlib import Path
import sqlite3
import tempfile
import tkinter as tk
from tkinter import ttk
import unittest
import sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from i18n import utiliser_langue,traduire_courant as t
from ui_palette import THEME_CLAIR,THEME_SOMBRE
import sensor_setup_ui
import sensor_test_ui
import sensor_test_paths


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class SensorTestUITests(unittest.TestCase):
    def test_demo_selection_opens_read_only_test_history_in_both_themes_and_languages(self):
        root=tk.Tk();root.withdraw();errors=[]
        root.report_callback_exception=lambda *args:errors.append(args[0].__name__)
        try:
            with tempfile.TemporaryDirectory() as folder,patch.dict(os.environ,{'BOTANEO_DEMO':'1'}),patch.object(sensor_test_paths,'DATA_DIR',Path(folder)):
                for language in ('fr','en'):
                    for palette in (THEME_CLAIR,THEME_SOMBRE):
                        with utiliser_langue(language):
                            setup=sensor_setup_ui.open_window(root,palette,on_bluetooth=lambda *args:True)
                            setup.geometry('560x450')
                            root.update()
                            buttons=[w for w in descendants(setup) if isinstance(w,tk.Button)]
                            next(w for w in buttons if w.cget('text')==t('sensor_pending_open')).invoke()
                            tree=next(w for w in descendants(setup) if isinstance(w,ttk.Treeview))
                            tree.selection_set(tree.get_children()[0])
                            next(w for w in buttons if w.cget('text')==t('sensor_test_open')).invoke()
                            root.update()
                            windows=[w for w in descendants(root) if isinstance(w,tk.Toplevel) and w is not setup]
                            self.assertEqual(len(windows),1)
                            test_window=windows[0]
                            self.assertIn('test',test_window.title().lower())
                            labels=[w.cget('text') for w in descendants(test_window) if isinstance(w,(tk.Button,ttk.Button))]
                            self.assertNotIn(t('watering_observation_edit'),labels)
                            self.assertNotIn(t('lighting_title'),labels)
                            self.assertNotIn(t('cycles'),labels)
                            self.assertEqual(len(list(Path(folder).rglob('*.sqlite3'))),1)
                            test_window.destroy();setup.destroy();root.update()
                self.assertEqual(errors,[])
        finally:root.destroy()

    def test_real_mode_reads_only_fixture_receipts_into_separate_archive(self):
        import json
        from contextlib import closing
        root=tk.Tk();root.withdraw()
        try:
            with tempfile.TemporaryDirectory() as folder:
                folder=Path(folder);source=folder/'real-fixture.db';target=folder/'test-data'
                address='AA:BB:CC:00:00:99'
                row={'sensor_id':address,'kind':'current','time_quality':'ntp',
                     'measured_at':'2020-01-01T12:00:00Z','temperature_c':22.5,
                     'moisture_percent':0,'illuminance_lux':0,'conductivity_us_cm':0,'raw':'0000'}
                with closing(sqlite3.connect(source)) as db,db:
                    db.execute('CREATE TABLE capteurs(id,nom,plante_id,adresse_ble,actif)')
                    db.execute('INSERT INTO capteurs VALUES(1,?,NULL,?,1)',('Sensor',address))
                    db.execute('CREATE TABLE raspberry_receipts(device_id,measurement_id,payload,received_at,disposition)')
                    db.execute("INSERT INTO raspberry_receipts VALUES('pi','id',?,'2020-01-01T12:01:00Z','unassigned')",(json.dumps(row),))
                before=source.read_bytes()
                with patch.dict(os.environ,{'BOTANEO_DEMO':'0'}),patch.object(sensor_test_paths,'DATA_DIR',target),patch.object(sensor_test_ui.database,'DB_PATH',source):
                    window=sensor_test_ui.open_window(root,THEME_CLAIR,address,'Sensor')
                    root.update()
                    testdb=next(target.rglob('*.sqlite3'))
                    with closing(sqlite3.connect(testdb)) as db:
                        self.assertEqual(db.execute('SELECT humidite,luminosite,conductivite FROM mesures').fetchone(),(0,0,0))
                    self.assertEqual(source.read_bytes(),before)
                    window.destroy();root.update()
        finally:root.destroy()


if __name__=='__main__':unittest.main()
