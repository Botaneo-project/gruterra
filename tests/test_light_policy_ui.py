import unittest,sys,sqlite3,tempfile
from pathlib import Path
from datetime import datetime,timedelta
from contextlib import closing
from unittest.mock import patch
import tkinter as tk
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import light_window_ui as ui
from i18n import utiliser_langue
from ui_palette import history_palette
from services.light_quality import set_policy

def walk(x):
 for c in x.winfo_children():yield c;yield from walk(c)
class LightPolicyUiTests(unittest.TestCase):
 def test_light_screen_excludes_only_configured_zero_without_deleting(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'test.sqlite'
   with closing(sqlite3.connect(path)) as db:
    db.executescript('CREATE TABLE capteurs(id INTEGER,plante_id INTEGER,actif INTEGER); CREATE TABLE mesures(id INTEGER,date_heure TEXT,temperature REAL,humidite REAL,luminosite REAL,conductivite REAL,donnees_brutes TEXT,capteur_id INTEGER);')
    db.execute('INSERT INTO capteurs VALUES(7,1,1)')
    now=datetime.now().replace(hour=12,minute=0,second=0,microsecond=0)
    for i,lux in enumerate((100,0,200)):
     db.execute('INSERT INTO mesures VALUES(?,?,?,?,?,?,?,?)',(i+1,(now+timedelta(minutes=i*10)).isoformat(),20,17,lux,50,None,7))
    db.commit();set_policy(db,1,7,True)
   root=tk.Tk();root.withdraw()
   try:
    for lang in ('fr','en'):
     for dark in (False,True):
      with utiliser_langue(lang),patch.object(ui.database,'get_connection',side_effect=lambda:sqlite3.connect(path)),patch.object(ui,'load',return_value={'start':'00:00','end':'23:59'}):
       w=ui.open_window(root,1,history_palette(dark));root.update()
       labels=[str(x.getvar(x.cget('textvariable'))) for x in walk(w) if isinstance(x,tk.Label) and x.cget('textvariable')]
       self.assertTrue(any('1' in x and ('exclu' in x.lower() or 'excluded' in x.lower()) for x in labels),labels)
       w.destroy()
    with closing(sqlite3.connect(path)) as db:self.assertEqual(db.execute('SELECT COUNT(*),SUM(luminosite=0) FROM mesures').fetchone(),(3,1))
   finally:root.destroy()
