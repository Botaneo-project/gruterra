import ast,sys,tempfile,sqlite3,unittest
from pathlib import Path
from unittest.mock import patch,Mock
from contextlib import closing
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import database,ajout_capteur

class AssignmentServiceTests(unittest.TestCase):
    def test_multiple_unassigned_later_link_and_no_duplicate(self):
        with tempfile.TemporaryDirectory() as folder,patch.object(database,'DB_PATH',Path(folder)/'_app/plantes.db'),patch.object(database,'_SCHEMA_INITIALISE',False):
            database.DB_PATH.parent.mkdir();database.initialiser_schema()
            one=ajout_capteur.ajouter('Fictional A','AA:BB:CC:00:00:01')
            two=ajout_capteur.ajouter('Fictional B','AA:BB:CC:00:00:02')
            self.assertIsNone(database.get_capteur(one)[3]);self.assertIsNone(database.get_capteur(two)[3])
            with self.assertRaises(ValueError):ajout_capteur.ajouter('Duplicate','aa-bb-cc-00-00-01')
            pid=database.ajouter_plante('Fictional rosemary','unknown')
            self.assertEqual(ajout_capteur.associer_en_attente(one,pid),one)
            self.assertEqual(database.get_capteur(one)[3],pid)
            with self.assertRaises(ValueError):ajout_capteur.associer_en_attente(two,pid)
            self.assertEqual(len(database.get_capteurs()),2)
            self.assertGreater(len(list((Path(folder)/'_security_backups/ajouts_capteurs').glob('*.db'))),0)

class AssignmentUiTests(unittest.TestCase):
    def test_existing_new_and_unassigned_keep_candidate(self):
        import tkinter as tk
        from tkinter import ttk
        from i18n import utiliser_langue,traduire_courant as t
        from ui_palette import THEME_CLAIR,THEME_SOMBRE
        source=Path(__file__).resolve().parents[1]/'_app/interface.py'
        node=next(n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='_ouvrir_ajout_capteur_ble')
        def walk(w):
            for child in w.winfo_children():yield child;yield from walk(child)
        for language,palette in [('fr',THEME_CLAIR),('en',THEME_SOMBRE)]:
            with utiliser_langue(language):
                for action in ('none','existing','new','pending'):
                    root=tk.Tk();root.withdraw()
                    try:
                        plants=[(1,'Fictional thyme')];db=Mock();db.get_plantes.side_effect=lambda:list(plants);db.get_capteurs.return_value=[];db.get_plante.side_effect=lambda pid:next(p for p in plants if p[0]==pid)
                        service=Mock();notice=Mock()
                        def create(*,on_created,parent):
                            child=tk.Toplevel(parent);plants.append((2,'Fictional rosemary'));on_created(2);return child
                        ns=dict(palette,tk=tk,ttk=ttk,root=root,t=t,database=db,ajout_capteur=service,messagebox=Mock(),netatmo_loading=False,sync_button={'state':'normal'},actualiser_interface=Mock(),status_var=notice,ouvrir_ajout_plante=create)
                        exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),ns)
                        candidate={'name':'Flower care fictional','address':'AA:BB:CC:00:00:02'}
                        if action=='pending':candidate['registered_id']=4
                        self.assertTrue(ns['_ouvrir_ajout_capteur_ble'](candidate));root.update()
                        win=next(w for w in root.winfo_children() if isinstance(w,tk.Toplevel))
                        combo=next(w for w in walk(win) if isinstance(w,ttk.Combobox))
                        if action in ('existing','pending'):combo.current(1)
                        if action=='new':
                            next(w for w in walk(win) if isinstance(w,tk.Button) and w.cget('text')==t('sensor_create_plant')).invoke();root.update()
                            self.assertEqual(combo.current(),2)
                        next(w for w in walk(win) if isinstance(w,tk.Button) and w.cget('text')==t('add')).invoke();root.update()
                        pid={'none':None,'existing':1,'new':2,'pending':1}[action]
                        if action=='pending':service.associer_en_attente.assert_called_once_with(4,1);service.ajouter.assert_not_called()
                        else:service.ajouter.assert_called_once_with(candidate['name'],candidate['address'],pid)
                        ns['messagebox'].showinfo.assert_called_once()
                    finally:root.destroy()

if __name__=='__main__':unittest.main()
