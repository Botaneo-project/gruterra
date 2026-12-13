import os,sys,time,json,copy,unittest,sqlite3,tempfile
import gc
from pathlib import Path
from datetime import datetime,timezone
from unittest.mock import patch
import tkinter as tk
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'_app'))
from i18n import utiliser_langue,traduire_courant as t
from ui_palette import history_palette
from seasonal_analysis.demo import example
from seasonal_panel import Panel,load_report

def descendants(w):
    for c in w.winfo_children():
        yield c
        yield from descendants(c)

def pump(root,condition):
    until=time.monotonic()+8
    while not condition():
        if time.monotonic()>until:raise AssertionError('Tk result timed out')
        root.update();time.sleep(.01)
    root.update()

class CoreUiTests(unittest.TestCase):
    def test_demo_cannot_read_private_sources(self):
        with patch('seasonal_analysis.reader.read_plant',side_effect=AssertionError('private read')):
            r=load_report('PRIVATE','PRIVATE','PRIVATE',12,'X',120,demo=True)
            self.assertEqual(r['environment']['status'],'fictional')
    def test_period_rejected_before_sources(self):
        with self.assertRaises(ValueError):load_report('x','x','x',1,'x',9)
    def test_independent_soil_with_missing_optional_files_no_mutation(self):
        from seasonal_analysis.demo import example
        with tempfile.TemporaryDirectory() as d:
            p=Path(d)/'data.db';c=sqlite3.connect(p)
            try:
                c.executescript('CREATE TABLE plantes(id,nom);CREATE TABLE capteurs(id,nom,plante_id);CREATE TABLE mesures(id,date_heure,temperature,humidite,luminosite,conductivite,donnees_brutes,capteur_id);CREATE TABLE arrosages(id,plante_id,date_heure,quantite_ml);')
                c.execute("INSERT INTO plantes VALUES(1,'X')");c.execute("INSERT INTO capteurs VALUES(1,'probe',1)")
                c.execute("INSERT INTO arrosages VALUES(1,1,'2026-12-01T10:00:00Z',60)")
                for i,h,v in ((1,9,15),(2,11,26),(3,17,20)):
                    c.execute('INSERT INTO mesures VALUES(?,?,?,?,?,?,?,?)',(i,f'2026-12-01T{h:02d}:00:00Z',20,v,300,42,None,1))
                c.commit()
            finally:c.close()
            before=p.read_bytes();files=set(Path(d).iterdir())
            r=load_report(p,Path(d)/'weather.db',Path(d)/'lamp.json',1,'X',120,now=datetime(2026,12,2,tzinfo=timezone.utc))
            self.assertEqual(p.read_bytes(),before);self.assertEqual(set(Path(d).iterdir()),files)
            self.assertEqual(r['environment']['status'],'unavailable');self.assertTrue(r['s0']['sensors'][0]['cycles'])

class UiTests(unittest.TestCase):
    def setUp(self):gc.collect()
    def tearDown(self):gc.collect()
    def test_four_variants_selection_copy_resize(self):
        root=tk.Tk();root.title('Gruterra — fictional test')
        errors=[];root.report_callback_exception=lambda *e:errors.append(str(e))
        results=[]
        try:
            for language in ('fr','en'):
                for dark in (False,True):
                    with utiliser_langue(language),self.subTest(language=language,dark=dark):
                        root.geometry('360x1200' if dark else '1000x1000')
                        p=Panel(root,1,'Demo',history_palette(dark),db_path='NEVER',weather_path='NEVER',schedule_path='NEVER',demo=True)
                        root.update();p.calculate.invoke();pump(root,lambda:not p.busy)
                        self.assertIsNotNone(p.report);self.assertEqual(len(root.winfo_children()),1)
                        self.assertTrue(p.entries);self.assertTrue(p.graph.find_all())
                        p.table.event_generate('<<TreeviewSelect>>');root.update()
                        self.assertIn('26',p.detail.cget('text'))
                        self.assertEqual(p.copy.cget('state'),'normal');p.copy.invoke()
                        self.assertIn(t('season_title'),root.clipboard_get())
                        self.assertNotIn('secret',root.clipboard_get())
                        root.geometry('360x1000');root.update();self.assertLessEqual(p.winfo_width(),360)
                        self.assertLessEqual(p.detail.winfo_width(),360)
                        results.append({'language':language,'dark':dark,'width':p.winfo_width(),'copy':True,'curve':True})
                        p.destroy();root.update();del p;gc.collect()
            self.assertFalse(errors)
            self.assertEqual(len(results),4)
        finally:root.destroy()
    def test_missing_air_and_undated_lamp_still_show_soil(self):
        root=tk.Tk()
        try:
            with utiliser_langue('fr'):
                r=example();r['environment']={'status':'unavailable'};r['daily_air']=[];r['schedule']={'status':'current_profile_undated','history':[]}
                p=Panel(root,1,'Demo',history_palette(True),db_path='x',weather_path='x',schedule_path='x',loader=lambda *a,**k:r)
                p.start();pump(root,lambda:not p.busy)
                self.assertTrue(p.table.get_children());self.assertTrue(p.graph.find_all())
                texts=[w.cget('text') for w in descendants(p) if isinstance(w,tk.Label)]
                self.assertIn(t('season_lamp_undated'),texts)
                p.destroy()
        finally:root.destroy()
    def test_error_retry_and_destroy_inflight(self):
        root=tk.Tk();errors=[];root.report_callback_exception=lambda *e:errors.append(str(e))
        try:
            def failing(*a,**kw):raise RuntimeError('secret token')
            p=Panel(root,1,'x',history_palette(),db_path='x',weather_path='x',schedule_path='x',loader=failing)
            p.start();pump(root,lambda:not p.busy)
            self.assertNotIn('secret',p.status.get());self.assertEqual(p.calculate.cget('state'),'normal')
            p.loader=lambda *a,**k:example();p.start();pump(root,lambda:not p.busy);self.assertIsNotNone(p.report)
            def slow(*a,**k):time.sleep(.15);return example()
            p.loader=slow;p.start();p.destroy()
            stop=time.monotonic()+.4
            while time.monotonic()<stop:root.update();time.sleep(.01)
            self.assertFalse(errors)
        finally:root.destroy()
    def test_no_cycle_or_sensor_still_renders_context(self):
        root=tk.Tk()
        try:
            r=example();r['s0']['sensors']=[];r['segments']=[]
            p=Panel(root,1,'x',history_palette(),db_path='x',weather_path='x',schedule_path='x',loader=lambda *a,**k:r)
            p.start();pump(root,lambda:not p.busy);self.assertEqual(p.entries,[]);self.assertIsNotNone(p.report)
            p.destroy()
        finally:root.destroy()
    def test_workspace_fold_targets_selected_plant_without_new_window(self):
        from contextlib import ExitStack
        sys.path.insert(0,str(ROOT/'tests'))
        from test_plant_navigation import NavigationUiTests,walk
        from plant_workspace import Workspace
        root=tk.Tk();root.geometry('900x850')
        try:
            with utiliser_langue('fr'),ExitStack() as stack:
                env=NavigationUiTests().fixture(stack)
                workspace=Workspace(root,env,lambda:None);workspace.pack(fill='both',expand=True);root.update()
                with patch('seasonal_panel.open_panel') as opened:
                    button=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')=='+ '+t('season_title'))
                    button.invoke();root.update();self.assertEqual(opened.call_args.args[1:3],(1,'Fictional Jade'))
                    workspace.move(1);root.update()
                    button=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')=='+ '+t('season_title'))
                    button.invoke();root.update();self.assertEqual(opened.call_args.args[1:3],(2,'Fictional HA'))
                    self.assertFalse(any(isinstance(w,tk.Toplevel) for w in descendants(root)))
                    env['synchroniser'].assert_not_called();env['ouvrir_arrosage_plante'].assert_not_called()
                workspace.destroy()
        finally:root.destroy()

if __name__=='__main__':unittest.main(verbosity=2)
