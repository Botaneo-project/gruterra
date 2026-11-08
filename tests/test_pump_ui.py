import sqlite3,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock
from contextlib import closing
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from i18n import utiliser_langue
from ui_palette import history_palette
import pump_ui
class PumpUiTests(unittest.TestCase):
 def test_disabled_no_implicit_write_in_both_themes_languages(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'fixture.sqlite'
   with closing(sqlite3.connect(path)) as db:
    db.execute('CREATE TABLE capteurs(id INTEGER,nom TEXT,adresse_ble TEXT,plante_id INTEGER,actif INTEGER)')
    db.execute("INSERT INTO capteurs VALUES(7,'Fixture','a',1,1)");db.commit()
   dbapi=Mock();dbapi.get_connection.side_effect=lambda:sqlite3.connect(path)
   dbapi.get_capteurs.return_value=[(7,'Fixture','a',1,'Plant',None,None,None,1,None)]
   root=tk.Tk();root.withdraw()
   try:
    for language in ('fr','en'):
     for dark in (False,True):
      with utiliser_langue(language):
       frame=tk.Frame(root);frame.pack();pump_ui.open_panel(frame,1,history_palette(dark),dbapi);root.update();frame.destroy()
    with closing(sqlite3.connect(path)) as db:self.assertIsNone(db.execute("SELECT name FROM sqlite_master WHERE name='pump_schedule_v1'").fetchone())
   finally:root.destroy()
 def test_configure_and_disable_explicitly(self):
  from contextlib import closing
  from tkinter import ttk
  from i18n import traduire_courant as tr
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'fixture.sqlite'
   with closing(sqlite3.connect(path)) as db:
    db.execute('CREATE TABLE capteurs(id INTEGER,nom TEXT,adresse_ble TEXT,plante_id INTEGER,actif INTEGER)')
    db.execute("INSERT INTO capteurs VALUES(7,'Fixture','a',1,1)");db.commit()
   dbapi=Mock();dbapi.get_connection.side_effect=lambda:sqlite3.connect(path)
   dbapi.get_capteurs.return_value=[(7,'Fixture','a',1,'Plant',None,None,None,1,None)];dbapi.get_mesures_capteur.return_value=[]
   root=tk.Tk();root.withdraw()
   try:
    with utiliser_langue('fr'):
     frame=tk.Frame(root);frame.pack();pump_ui.open_panel(frame,1,history_palette(True),dbapi);root.update()
     children=frame.winfo_children();check=next(x for x in children if isinstance(x,tk.Checkbutton));entries=[x for x in children if isinstance(x,tk.Entry)]
     combo=next(x for x in children if isinstance(x,ttk.Combobox));button=next(x for x in children if isinstance(x,tk.Button) and x.cget('text')==tr('pump_save'))
     check.invoke();entries[0].insert(0,'2026-10-27 10:30');entries[1].insert(0,'6');combo.current(0);button.invoke();root.update()
     with closing(sqlite3.connect(path)) as db:self.assertEqual(db.execute('SELECT enabled,interval_days,sensor_id FROM pump_schedule_v1').fetchone(),(1,6,7))
     check.invoke();button.invoke();root.update()
     with closing(sqlite3.connect(path)) as db:self.assertEqual(db.execute('SELECT enabled FROM pump_schedule_v1').fetchone()[0],0)
   finally:root.destroy()
 def test_can_enable_without_first_event_time(self):
  from contextlib import closing
  from tkinter import ttk
  from i18n import traduire_courant as tr
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'fixture.sqlite'
   with closing(sqlite3.connect(path)) as db:
    db.execute('CREATE TABLE capteurs(id INTEGER,nom TEXT,adresse_ble TEXT,plante_id INTEGER,actif INTEGER)');db.execute("INSERT INTO capteurs VALUES(7,'Fixture','a',1,1)");db.commit()
   dbapi=Mock();dbapi.get_connection.side_effect=lambda:sqlite3.connect(path);dbapi.get_capteurs.return_value=[(7,'Fixture','a',1,'Plant',None,None,None,1,None)];dbapi.get_mesures_capteur.return_value=[]
   root=tk.Tk();root.withdraw()
   try:
    with utiliser_langue('fr'):
     frame=tk.Frame(root);frame.pack();pump_ui.open_panel(frame,1,history_palette(False),dbapi);root.update();children=frame.winfo_children()
     next(x for x in children if isinstance(x,tk.Checkbutton)).invoke()
     entries=[x for x in children if isinstance(x,tk.Entry)];entries[1].insert(0,'6')
     next(x for x in children if isinstance(x,ttk.Combobox)).current(0)
     next(x for x in children if isinstance(x,tk.Button) and x.cget('text')==tr('pump_save')).invoke();root.update()
     with closing(sqlite3.connect(path)) as db:self.assertEqual(db.execute('SELECT enabled,first,interval_days FROM pump_schedule_v1').fetchone(),(1,None,6))
     self.assertTrue(any(isinstance(x,tk.Label) and x.cget('textvariable') and 'impossible' in str(x.getvar(x.cget('textvariable'))) for x in children))
   finally:root.destroy()
 def test_candidate_is_presented_as_estimate_in_both_languages(self):
  from datetime import datetime,date
  from unittest.mock import patch
  from contextlib import closing
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'fixture.sqlite'
   with closing(sqlite3.connect(path)) as db:
    db.execute('CREATE TABLE capteurs(id INTEGER,nom TEXT,adresse_ble TEXT,plante_id INTEGER,actif INTEGER)');db.commit()
   api=Mock();api.get_connection.side_effect=lambda:sqlite3.connect(path);api.get_capteurs.return_value=[]
   point=lambda h,v:(datetime(2026,10,27,h),v)
   value={'state':'observed_candidate','candidate':{'baseline':point(9,11),'first_high':point(10,46),'confirmed':point(11,45)},'indicative_date':date(2026,11,2)}
   root=tk.Tk();root.withdraw()
   try:
    for lang in ('fr','en'):
     for dark in (False,True):
      with utiliser_langue(lang),patch.object(pump_ui,'evaluate_profile',return_value=value):
       frame=tk.Frame(root);frame.pack();pump_ui.open_panel(frame,1,history_palette(dark),api);root.update()
       texts=[str(x.getvar(x.cget('textvariable'))) for x in frame.winfo_children() if isinstance(x,tk.Label) and x.cget('textvariable')]
       self.assertTrue(any('02/11/2026' in text and '11' in text and '46' in text for text in texts));frame.destroy()
   finally:root.destroy()
