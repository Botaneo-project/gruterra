import ast,sys,unittest,tkinter as tk
from tkinter import ttk
from pathlib import Path
from datetime import datetime
from zoneinfo import ZoneInfo
from unittest.mock import patch,Mock
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from ui_palette import THEME_CLAIR,THEME_SOMBRE,graph_palette,recolor_widgets
from light_schedule import selected_window_summary
from home_assistant_dashboard import period_bounds
from i18n import utiliser_langue,traduire_courant as t

def walk(parent):
    for child in parent.winfo_children():yield child;yield from walk(child)

class ReadabilityRulesTests(unittest.TestCase):
    def test_mean_uses_only_configured_window_and_preserves_zero(self):
        rows=[{'at':'2026-10-20T'+hour,'lux':value} for hour,value in [('08:00',9999),('09:00',0),('10:00',100),('11:00',200),('15:00',9999)]]
        result=selected_window_summary(rows,{'start':'09:00','end':'15:00'})
        self.assertEqual(result['mean'],100);self.assertEqual(result['count'],3)
    def test_duplicate_and_conflicting_instants_do_not_inflate_confidence(self):
        rows=[{'at':'2026-10-20T09:00','lux':10}]*10
        self.assertIsNone(selected_window_summary(rows,{'start':'09:00','end':'15:00'})['mean'])
        rows.append({'at':'2026-10-20T09:00','lux':99})
        self.assertEqual(selected_window_summary(rows,{'start':'09:00','end':'15:00'})['count'],0)
    def test_schedule_history_and_overnight_are_respected(self):
        item={'start':'22:00','end':'02:00','history':[{'from':'2026-10-01','start':'09:00','end':'12:00'},{'from':'2026-10-20','start':'22:00','end':'02:00'}]}
        rows=[{'at':stamp,'lux':value} for stamp,value in [('2026-10-19T10:00',100),('2026-10-20T23:00',200),('2026-10-21T01:00',300),('2026-10-20T10:00',9999)]]
        self.assertEqual(selected_window_summary(rows,item)['mean'],200)
    def test_day_bounds_follow_paris_dst(self):
        start,end=map(datetime.fromisoformat,period_bounds('day','25/10/2026'))
        self.assertEqual((end-start).total_seconds()/3600,25)
        self.assertEqual(period_bounds('all'),(None,None))
        with self.assertRaises(ValueError):period_bounds('day','bad-date')
    def test_graph_palette_uses_view_theme(self):
        self.assertEqual(graph_palette(THEME_CLAIR)['CARD'],THEME_CLAIR['CARD'])
        self.assertNotEqual(graph_palette(THEME_CLAIR)['WATER'],graph_palette(THEME_SOMBRE)['WATER'])

class ReadabilityUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.root=tk.Tk();cls.root.withdraw()
    @classmethod
    def tearDownClass(cls):cls.root.destroy()
    def test_recolor_preserves_form_and_canvas_values(self):
        window=tk.Toplevel(self.root);entry=tk.Entry(window,bg=THEME_SOMBRE['CARD'],fg=THEME_SOMBRE['TEXT']);entry.pack();entry.insert(0,'unsaved')
        primary=tk.Button(window,bg=THEME_SOMBRE['GREEN'],fg='#000000');primary.pack()
        graph=tk.Canvas(window,bg=THEME_SOMBRE['CARD']);graph.pack();point=graph.create_text(10,10,text='90 lux',fill=THEME_SOMBRE['TEXT'])
        try:
            recolor_widgets(window,THEME_SOMBRE,THEME_CLAIR)
            from ui_palette import readable_text
            self.assertEqual(primary.cget('foreground'),readable_text(THEME_CLAIR['GREEN']))
            self.assertEqual(entry.get(),'unsaved');self.assertEqual(graph.cget('background'),THEME_CLAIR['CARD'])
            self.assertEqual(graph.itemcget(point,'fill'),THEME_CLAIR['TEXT'])
        finally:window.destroy()
    def test_dashboard_day_is_selectable_and_passed_to_archive_query(self):
        from home_assistant_dashboard import open_window
        mapping={'model':'ZS-304Z','hardware_id':'zigbee:0011223344556677','metric':'soil_moisture'}
        with patch.dict('os.environ',{'BOTANEO_DEMO':'0'}),patch('home_assistant_view.read_rows',return_value=[]) as read,patch('home_assistant_view.plants',return_value=[]),patch('sensor_conversion_notes.load_notes',return_value=[]):
            window=open_window(self.root,THEME_CLAIR,config={'entities':[mapping]})
            try:
                window.update();boxes=[w for w in walk(window) if isinstance(w,ttk.Combobox)]
                day=next(w for w in boxes if str(w.cget('state'))=='normal')
                day.set('20/10/2026');day.event_generate('<Return>');window.update()
                # Trigger the bound handler directly; withdrawn desktop focus may suppress Return.
                period=next(w for w in boxes if t('ha_period_day') in w.cget('values'))
                period.current(1);period.event_generate('<<ComboboxSelected>>');window.update()
                self.assertEqual(read.call_args.kwargs['start'],'2026-10-19T22:00:00+00:00')
                self.assertEqual(read.call_args.kwargs['end'],'2026-10-20T22:00:00+00:00')
            finally:window.destroy()
    def test_about_small_window_keeps_actions_and_uses_selected_palette(self):
        self.root.deiconify();self.root.update()
        path=Path(__file__).resolve().parents[1]/'_app/interface.py'
        node=next(n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='ouvrir_a_propos')
        for lang in ('fr','en'):
            for palette in (THEME_CLAIR,THEME_SOMBRE):
                with utiliser_langue(lang):
                    env={**palette,'tk':tk,'ttk':ttk,'root':self.root,'t':t,'texte_a_propos':lambda **kwargs:'Fictional local diagnostics','status_var':tk.StringVar(master=self.root),'ouvrir_parametres':Mock()}
                    exec(compile(ast.Module(body=[node],type_ignores=[]),'about_test','exec'),env);env['ouvrir_a_propos']()
                    window=next(w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel))
                    try:
                        window.geometry('620x440');window.update()
                        text=next(w for w in walk(window) if isinstance(w,tk.Text))
                        self.assertEqual(text.cget('background'),palette['BG'])
                        for button in (w for w in walk(window) if isinstance(w,tk.Button)):
                            self.assertTrue(button.winfo_ismapped());self.assertLessEqual(button.winfo_rooty()+button.winfo_height(),window.winfo_rooty()+window.winfo_height())
                    finally:window.destroy()
