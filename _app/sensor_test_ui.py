"""Display unassigned sensor receipts in a separate, read-only-to-the-view archive."""
from contextlib import closing
from datetime import datetime,timedelta
import os
from pathlib import Path
import sqlite3
import tkinter as tk
from tkinter import messagebox
import database
from botaneo_config import DATA_DIR
from i18n import traduire_courant as t
from sensor_test_store import refresh
from sensor_test_paths import archive_path


class TestHistory:
    def __init__(self,path):self.path=Path(path)
    def get_plante(self,plant_id):
        with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)) as db:
            return db.execute('SELECT id,nom,espece,emplacement,zone FROM plantes WHERE id=?',(plant_id,)).fetchone()
    def get_mesures(self,plante_id=None,limite=50):
        with closing(sqlite3.connect(self.path.as_uri()+'?mode=ro',uri=True)) as db:
            return db.execute('SELECT id,date_heure,temperature,humidite,luminosite,conductivite,donnees_brutes,capteur_id FROM mesures WHERE capteur_id=1 ORDER BY date_heure DESC LIMIT ?',(limite,)).fetchall()
    def get_arrosages_plante(self,*args,**kwargs):return []
    def get_journal_plante(self,*args,**kwargs):return []
    def get_reperes_analyse_actifs(self):return []


def demo_archive(path):
    path.parent.mkdir(parents=True,exist_ok=True)
    with closing(sqlite3.connect(path)) as db,db:
        db.execute('CREATE TABLE IF NOT EXISTS plantes(id INTEGER PRIMARY KEY,nom TEXT,espece TEXT,emplacement TEXT,zone TEXT)')
        db.execute('CREATE TABLE IF NOT EXISTS mesures(id INTEGER PRIMARY KEY,date_heure TEXT,temperature REAL,humidite REAL,luminosite REAL,conductivite REAL,donnees_brutes TEXT,capteur_id INTEGER)')
        db.execute("INSERT OR IGNORE INTO plantes VALUES(1,'Flower care · TEST',NULL,NULL,NULL)")
        for i,lux in enumerate((0,80,220),1):
            at=(datetime.now()-timedelta(hours=3-i)).isoformat(timespec='seconds')
            db.execute('INSERT OR IGNORE INTO mesures VALUES(?,?,?,?,?,?,?,?)',(i,at,20+i,10+i,lux,0,'demo',1))


def open_window(parent,palette,address,name,*,demo_archived=False):
    demo=os.environ.get('BOTANEO_DEMO')=='1'
    from sensor_test_paths import archive_path as resolve_archive
    path=resolve_archive(address,demo)
    existed=path.exists()
    if demo:
        demo_archive(path)
        result={'status':'frozen_assigned' if demo_archived else 'test'}
    else:
        result=refresh(database.DB_PATH,path,address)
        if result['status']=='frozen_assigned' and not existed:
            messagebox.showinfo(t('sensor_test_title').format(name=name),t('sensor_test_no_sensor'),parent=parent)
            return None
    from vue_historique import ouvrir_historique
    window=tk.Toplevel(parent)
    window.configure(bg=palette['BG'])
    text=t('sensor_test_frozen' if result['status']=='frozen_assigned' else 'sensor_test_notice')
    banner=tk.Label(window,text=text,bg=palette['LIGHT_BLUE'],fg=palette['TEXT'],
                    justify='left',anchor='w',wraplength=760,padx=12,pady=8)
    banner.pack(fill='x',padx=10,pady=(8,0))
    banner.bind('<Configure>',lambda event:banner.configure(wraplength=max(120,event.width-24)))
    try:
        ouvrir_historique(window,1,host=window,palette=palette,on_close=window.destroy,
                          database_view=TestHistory(path),test_mode=True)
    except Exception:
        window.destroy()
        raise
    window.title(t('sensor_test_title').format(name=name))
    return window
