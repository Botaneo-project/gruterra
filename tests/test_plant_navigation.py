"""Browse real UI components with fictional data and all real DB access blocked."""
import ast,sqlite3,sys,unittest,os
from pathlib import Path
from datetime import datetime,timedelta
from contextlib import ExitStack,contextmanager
from types import SimpleNamespace
from unittest.mock import Mock,patch
import tkinter as tk
from tkinter import ttk
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT/'_app'))
from plant_navigation import Selection,has_sensor,needs_attention
from plant_workspace import Workspace
from ui_palette import history_palette
from i18n import utiliser_langue,traduire_courant as t
import database,light_window_ui,home_assistant_summary,home_assistant_ui,home_assistant_view

def walk(widget):
    for child in widget.winfo_children():yield child;yield from walk(child)

class NavigationRulesTests(unittest.TestCase):
    def test_order_boundaries_and_view_are_stable(self):
        state=Selection();state.update([3,1,1,2]);state.view='history';state.history={'series':'Humidité'}
        self.assertFalse(state.move(-1));self.assertTrue(state.move(1));self.assertEqual(state.current,1)
        state.update([1,2]);self.assertEqual(state.current,1);self.assertEqual(state.view,'history')
        self.assertEqual(state.history['series'],'Humidité');state.update([]);self.assertIsNone(state.current)
    def test_connected_only_plant_has_a_sensor_and_info_is_not_watch(self):
        self.assertTrue(has_sensor(2,None,[{'plant_id':2}]))
        self.assertFalse(has_sensor(1,None,[{'plant_id':2}]))
        self.assertFalse(needs_attention([{'niveau':'info'}]));self.assertTrue(needs_attention([{'niveau':'danger'}]))
    def test_actual_filter_counts_connected_sensor_and_excludes_info(self):
        tree=ast.parse((ROOT/'_app/interface.py').read_text(encoding='utf-8'))
        code=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='plante_passe_filtres'],type_ignores=[])
        env={'t':t,'valeur_filtre_plante':lambda value:value,'obtenir_capteur_plante':lambda pid:None,
             'filtre_zone_var':SimpleNamespace(get=lambda:'Toutes'),'filtre_piece_var':SimpleNamespace(get=lambda:'Toutes'),
             'filtre_capteur_var':SimpleNamespace(get=lambda:'Avec capteur'),'filtre_attention_var':SimpleNamespace(get=lambda:'Toutes'),
             'alerte_principale_plante':lambda pid:{'niveau':'info'}}
        exec(compile(code,'actual_plant_filter','exec'),env)
        with patch('plant_navigation.connected_mappings',return_value=[{'plant_id':2}]):
            self.assertTrue(env['plante_passe_filtres']((2,'B',None,None,None)))
            self.assertFalse(env['plante_passe_filtres']((1,'A',None,None,None)))
            env['filtre_attention_var']=SimpleNamespace(get=lambda:t('decision_watch'))
            self.assertFalse(env['plante_passe_filtres']((2,'B',None,None,None)))
    def test_global_weather_does_not_enter_plant_alerts(self):
        from test_alerts_consistency import functions,NOW
        env=functions();env['prevision_2h_data']={'date':NOW.isoformat(),'rafale':80,'pluie_2h':8}
        self.assertTrue(env['construire_alertes']([]))
        self.assertEqual(env['construire_alertes']([],inclure_globales=False),[])

class NavigationUiTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root=tk.Tk();cls.root.withdraw()
    @classmethod
    def tearDownClass(cls):cls.root.destroy()
    def fixture(self,stack):
        plants=[(1,'Fictional Jade','Crassula','Room A','Indoor'),(2,'Fictional HA','Other','Room B','Indoor'),(3,'Fictional Empty',None,None,None)]
        readings={1:[(1,datetime.now().isoformat(),22,18,300,52,None,7)],2:[],3:[]}
        stack.enter_context(patch.object(database,'get_plantes',return_value=plants))
        stack.enter_context(patch.object(database,'get_plante',side_effect=lambda pid:next(p for p in plants if p[0]==pid)))
        stack.enter_context(patch.object(database,'get_mesures',side_effect=lambda plante_id=None,limite=50:readings.get(plante_id,[])))
        stack.enter_context(patch.object(database,'get_capteur',return_value=(7,'Fictional local sensor')))
        stack.enter_context(patch.object(database,'get_capteurs',return_value=[]))
        stack.enter_context(patch.object(database,'get_derniere_session_arrosage',return_value=None))
        for name in ('get_arrosages_plante','get_journal_plante','get_reperes_analyse_actifs'):
            stack.enter_context(patch.object(database,name,return_value=[]))
        def memory_connection():
            db=sqlite3.connect(':memory:')
            db.executescript('CREATE TABLE mesures(date_heure TEXT,luminosite REAL,capteur_id INTEGER); CREATE TABLE capteurs(id INTEGER,plante_id INTEGER);')
            db.execute('INSERT INTO capteurs VALUES(7,1)')
            db.execute('INSERT INTO mesures VALUES(?,300,7)',(datetime.now().isoformat(),));db.commit()
            return db
        stack.enter_context(patch.object(database,'get_connection',side_effect=memory_connection))
        stack.enter_context(patch.object(light_window_ui,'load',return_value=None))
        stack.enter_context(patch.object(home_assistant_summary,'load_summary',return_value={'ok':True,'devices':[]}))
        stack.enter_context(patch.object(home_assistant_ui,'load',return_value={'entities':[]}))
        stack.enter_context(patch.object(home_assistant_view,'plants',return_value=[(p[0],p[1]) for p in plants]))
        env={**history_palette(False),'database':database,'plante_passe_filtres':lambda plant:True,'synchroniser':Mock(),
             'ouvrir_arrosage_plante':Mock(),'afficher_resume_arrosage':Mock(),'formater_date':str,'etat_fraicheur_mesure':lambda date:('recent',None,None),
             'obtenir_derniere_mesure':lambda pid:next(iter(readings[pid]),None),'ouvrir_evaluation_sante_plante':Mock(),'reinitialiser_filtres_plantes':lambda command:command()}
        return env
    def workspace(self,env):
        window=tk.Toplevel(self.root);window.geometry('780x600')
        workspace=Workspace(window,env,lambda:None);workspace.pack(fill='both',expand=True);window.update()
        return window,workspace
    def test_copy_summary_targets_current_plant_and_reports_result(self):
        for language in ('fr','en'):
            for dark in (False,True):
                with self.subTest(language=language,dark=dark),ExitStack() as stack:
                    stack.enter_context(utiliser_langue(language))
                    env=self.fixture(stack);env.update(history_palette(dark))
                    copy=Mock(return_value=True);env['copier_analyse_plante']=copy
                    window,workspace=self.workspace(env)
                    try:
                        button=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')==t('copy_plant_analysis'))
                        button.invoke();window.update();copy.assert_called_with(1)
                        self.assertTrue(any(isinstance(w,tk.Label) and w.cget('text')==t('plant_summary_copied') for w in walk(workspace.page)))
                        workspace.move(1);window.update()
                        button=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')==t('copy_plant_analysis'))
                        button.invoke();window.update();copy.assert_called_with(2)
                        copy.return_value=False;button.invoke();window.update()
                        self.assertTrue(any(isinstance(w,tk.Label) and w.cget('text')==t('plant_summary_copy_failed') for w in walk(workspace.page)))
                    finally:window.destroy()
    def test_embedded_views_and_switching_never_create_extra_windows(self):
        for language in ('fr','en'):
            for dark in (False,True):
                with self.subTest(language=language,dark=dark),ExitStack() as stack:
                    stack.enter_context(utiliser_langue(language));env=self.fixture(stack);env.update(history_palette(dark))
                    window,workspace=self.workspace(env)
                    try:
                        for view in ('history','light','sensors','watering','summary'):
                            workspace.show(view);window.update()
                            self.assertFalse([(str(w),w.title()) for w in walk(window) if isinstance(w,tk.Toplevel)], (view,language,dark))
                            workspace.move(1);window.update();self.assertEqual(workspace.selection.view,view)
                            self.assertTrue(workspace.choice.winfo_ismapped())
                            workspace.move(-1)
                        env['synchroniser'].assert_not_called();env['ouvrir_arrosage_plante'].assert_not_called()
                        self.assertLessEqual(workspace.next.winfo_rootx()+workspace.next.winfo_width(),window.winfo_rootx()+window.winfo_width())
                    finally:window.destroy()
    def test_history_filters_and_missing_day_are_preserved_across_plants(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                workspace.selection.history.update(period='period_day',series='Humidité',day='01/01/1999')
                workspace.show('history');window.update();workspace.move(1);window.update()
                self.assertEqual(workspace.selection.history['day'],'01/01/1999')
                self.assertEqual(workspace.selection.history['series'],'Humidité')
                self.assertEqual(workspace.selection.history['period'],'period_day')
            finally:window.destroy()
    def test_dirty_lighting_prevents_navigation_and_background_update_keeps_page(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                workspace.show('light');window.update()
                entry=next(w for w in walk(workspace.page) if isinstance(w,tk.Entry) and w.get()=='09:50')
                entry.delete(0,'end');entry.insert(0,'10:00');page=workspace.page
                with patch.object(light_window_ui.messagebox,'askyesno',return_value=False):
                    workspace.move(1);self.assertEqual(workspace.selection.current,1)
                workspace.refresh(preserve_view=True);self.assertIs(workspace.page,page);self.assertEqual(entry.get(),'10:00')
            finally:window.destroy()
    def test_search_empty_selection_and_water_identity(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                workspace.move(1);workspace.water()
                self.assertEqual(env['ouvrir_arrosage_plante'].call_args.args,(2,'Fictional HA'))
                self.assertTrue(callable(env['ouvrir_arrosage_plante'].call_args.kwargs['on_saved']))
                workspace.search.set('missing');window.update();self.assertIsNone(workspace.selection.current)
                self.assertEqual(str(workspace.previous['state']),'disabled');self.assertEqual(str(workspace.next['state']),'disabled')
                workspace.search.set('Room B');window.update();self.assertEqual(workspace.selection.ids,[2])
            finally:window.destroy()

    def test_late_data_notification_keeps_new_plant_and_current_metric(self):
        from ui_data_events import notifier_donnees_modifiees
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                workspace.selection.history['series']='Humidité';workspace.show('history');workspace.move(1);window.update()
                page=workspace.page
                notifier_donnees_modifiees(self.root);window.update()
                self.assertEqual(workspace.selection.current,2);self.assertIs(workspace.page,page)
                self.assertEqual(workspace.selection.history['series'],'Humidité')
                self.assertEqual(database.get_mesures.call_args.kwargs['plante_id'],2)
            finally:window.destroy()

    def test_watering_cancel_protects_unsaved_quantity_without_recording(self):
        tree=ast.parse((ROOT/'_app/interface.py').read_text(encoding='utf-8'))
        code=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='ouvrir_arrosage_plante'],type_ignores=[])
        from tkinter import messagebox
        for language in ('fr','en'):
            with utiliser_langue(language):
                db=SimpleNamespace(enregistrer_arrosage_plante=Mock(side_effect=AssertionError('no watering permitted')))
                env={**history_palette(False),'tk':tk,'ttk':ttk,'root':self.root,'t':t,'messagebox':messagebox,'database':db}
                exec(compile(code,'real_watering_dialog','exec'),env)
                env['ouvrir_arrosage_plante'](2,'Fictional HA')
                dialog=next(w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel))
                try:
                    entry=next(w for w in walk(dialog) if isinstance(w,tk.Entry) and not isinstance(w,ttk.Combobox))
                    entry.insert(0,'40')
                    cancel=next(w for w in walk(dialog) if isinstance(w,tk.Button) and w.cget('text')==t('cancel'))
                    with patch.object(messagebox,'askyesno',return_value=False):cancel.invoke()
                    self.assertTrue(dialog.winfo_exists());self.assertEqual(entry.get(),'40')
                    with patch.object(messagebox,'askyesno',return_value=True):cancel.invoke()
                    self.assertFalse(dialog.winfo_exists());db.enregistrer_arrosage_plante.assert_not_called()
                finally:
                    if dialog.winfo_exists():dialog.destroy()

    def test_reset_clears_search_and_both_visible_filter_controls(self):
        with ExitStack() as stack:
            env=self.fixture(stack)
            env.update(filtre_capteur_var=tk.StringVar(master=self.root,value='Avec capteur'),filtre_attention_var=tk.StringVar(master=self.root,value=t('decision_watch')),filtre_zone_var=tk.StringVar(master=self.root,value='Indoor'))
            window,workspace=self.workspace(env)
            try:
                workspace.search.set('Room B');window.update();self.assertEqual(workspace.selection.ids,[2])
                workspace.reset_filters();window.update()
                self.assertEqual(workspace.search.get(),'');self.assertEqual(workspace.source.current(),0);self.assertFalse(workspace.watch.get())
                self.assertTrue(all(v=='Toutes' for v in workspace.filter_values().values()));self.assertEqual(workspace.selection.ids,[1,2,3])
            finally:window.destroy()

    def test_rejected_filter_change_restores_query_and_preserves_draft(self):
        with ExitStack() as stack:
            env=self.fixture(stack);env['filtre_capteur_var']=tk.StringVar(master=self.root,value='Toutes')
            window,workspace=self.workspace(env)
            try:
                workspace.show('light');window.update()
                entry=next(w for w in walk(workspace.page) if isinstance(w,tk.Entry) and w.get()=='09:50')
                entry.delete(0,'end');entry.insert(0,'10:00');page=workspace.page
                with patch.object(light_window_ui.messagebox,'askyesno',return_value=False) as ask:
                    env['filtre_capteur_var'].set('Sans capteur');workspace.search.set('Room B')
                    self.assertEqual(ask.call_count,1)
                self.assertEqual(workspace.search.get(),'');self.assertEqual(env['filtre_capteur_var'].get(),'Toutes')
                self.assertIs(workspace.page,page);self.assertEqual(entry.get(),'10:00')
            finally:window.destroy()

    def test_snapshot_restores_plant_view_and_history_after_home_return(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                workspace.search.set('Fictional');workspace.move(1)
                workspace.selection.history.update(series='Humidité',period='period_day',day='01/01/1999');workspace.show('history')
                state=workspace.snapshot();workspace.destroy()
                restored=Workspace(window,env,lambda:None,state=state);restored.pack(fill='both',expand=True);window.update()
                self.assertEqual(restored.selection.current,2);self.assertEqual(restored.selection.view,'history')
                self.assertEqual(restored.selection.history['day'],'01/01/1999');self.assertEqual(restored.search.get(),'Fictional')
            finally:window.destroy()

    def test_summary_has_real_graph_and_collapsed_details_without_network(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                self.assertTrue(workspace.page.overview_graph.winfo_ismapped())
                home_assistant_summary.load_summary.assert_not_called()
                self.assertEqual(workspace.selection.history.get('series','Lumière'),'Lumière')
                details=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')=='+ '+t('nav_details'))
                details.invoke();window.update();home_assistant_summary.load_summary.assert_called_once()
                workspace.show('watering');window.update()
                self.assertFalse(any(isinstance(w,ttk.Treeview) for w in walk(workspace.page)))
                env['synchroniser'].assert_not_called()
            finally:window.destroy()

    def test_fractioned_session_and_missed_followup_are_visible(self):
        with ExitStack() as stack:
            env=self.fixture(stack)
            a=(71,1,'2026-10-20T22:07:00',30);b=(72,1,'2026-10-20T22:18:00',40)
            session={'fractionnee':True,'quantite_totale_ml':70,'date_debut':datetime(2026,10,20,22,7),'apports':[a,b],'dernier':b}
            stack.enter_context(patch.object(database,'get_derniere_session_arrosage',return_value=session))
            stack.enter_context(patch('watering_schedule.checkpoints_status',return_value=[('post_arrosage_10min','manquee','2026-10-20T22:28:00')]))
            window,workspace=self.workspace(env)
            try:
                text=' '.join(str(w.cget('text')) for w in walk(workspace.page) if isinstance(w,tk.Label))
                self.assertIn('70 ml',text);self.assertIn(t('watering_followup_state_manquee'),text)
            finally:window.destroy()

    def test_sensor_setup_opening_has_no_discovery_and_demo_scan_is_simulated(self):
        from sensor_setup_ui import open_window
        import sensor_discovery
        with patch.object(sensor_discovery,'discover_ble') as scan, patch.object(database,'get_capteurs') as db:
            window=open_window(self.root,history_palette(True),on_bluetooth=Mock())
            try:
                window.update();scan.assert_not_called();db.assert_not_called()
                from meteo_nappes import harmoniser
                table=next(w for w in walk(window) if isinstance(w,ttk.Treeview))
                foreground=ttk.Style(table).lookup(table.cget('style')+'.Heading','foreground')
                self.assertEqual(foreground,history_palette(True)['TEXT'])
            finally:window.destroy()

    def test_copy_day_is_near_filters_in_summary_and_history_with_day_guard(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                for view in ('summary','history'):
                    workspace.selection.history.clear();workspace.show(view);window.update()
                    button=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')==t('copy_day'))
                    self.assertTrue(button.winfo_ismapped());self.assertEqual(button.cget('state'),'disabled')
                    self.assertTrue(any(isinstance(w,ttk.Combobox) for w in walk(button.master.master)))
                    period=next(w for w in walk(workspace.page) if isinstance(w,ttk.Combobox) and t('period_all') in w.cget('values'))
                    period.set(t('period_day'));period.event_generate('<<ComboboxSelected>>');window.update()
                    self.assertEqual(button.cget('state'),'normal')
                    button.invoke();window.update()
                    self.assertIn('Fictional Jade',window.clipboard_get())
                    if view=='history':
                        observation=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')==t('watering_observation_edit'))
                        self.assertLess(observation.winfo_width(),window.winfo_width()*0.75)
            finally:window.destroy()

    def test_history_theme_follows_workspace_and_schedule_mean_is_visible(self):
        import light_schedule
        with ExitStack() as stack:
            env=self.fixture(stack)
            stack.enter_context(patch.object(light_schedule,'load',return_value={'start':'09:00','end':'15:00'}))
            database.get_mesures.side_effect=lambda plante_id=None,limite=50:[(index,'2026-10-20T'+hour,22,18,lux,52,None,7) for index,(hour,lux) in enumerate([('09:00',0),('10:00',100),('11:00',200)],1)]
            env.update(history_palette(False));window,workspace=self.workspace(env)
            try:
                graph=workspace.page.overview_graph
                self.assertEqual(graph.cget('background'),env['CARD'])
                labels=[w for w in walk(workspace.page) if isinstance(w,tk.Label) and w.cget('textvariable')]
                self.assertTrue(any('100 lux' in str(w.getvar(w.cget('textvariable'))) and '09:00' in str(w.getvar(w.cget('textvariable'))) for w in labels))
                env.update(history_palette(True));workspace.refresh(preserve_view=True);window.update()
                self.assertEqual(workspace.page.overview_graph.cget('background'),env['CARD'])
            finally:window.destroy()

    def test_observation_action_targets_selected_raw_addition(self):
        import watering_observations
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            database.get_arrosages_plante.return_value=[(22,1,'2026-10-20T20:10:00',40,None,None,None,'second','water'),(11,1,'2026-10-20T20:00:00',30,None,None,None,'first','water')]
            try:
                workspace.show('watering');window.update()
                button=next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')==t('nav_complete_water'))
                self.assertEqual(button.cget('state'),'disabled')
                table=next(w for w in walk(workspace.page) if isinstance(w,ttk.Treeview))
                table.selection_set(table.get_children()[1]);window.update()
                self.assertEqual(button.cget('state'),'normal')
                with patch.object(watering_observations,'open_editor') as editor:
                    button.invoke();self.assertEqual(editor.call_args.kwargs['watering_id'],11)
                    self.assertEqual(editor.call_args.args[1],1)
                env['ouvrir_arrosage_plante'].assert_not_called()
            finally:window.destroy()

    def test_watering_table_preserves_fractions_and_shows_observations(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                database.get_arrosages_plante.return_value=[(2,1,'2026-10-20T20:10:00',40,None,None,None,'second','fictional water'),(1,1,'2026-10-20T20:00:00',30,None,None,None,'first','fictional water')]
                database.get_journal_plante.return_value=[(1,1,'2026-10-20T21:00:00','observation','Fictional leaves','Fictional note','demo')]
                workspace.show('watering');window.update()
                tables=[w for w in walk(workspace.page) if isinstance(w,ttk.Treeview)]
                self.assertEqual(len(tables),1)
                next(w for w in walk(workspace.page) if isinstance(w,tk.Button) and w.cget('text')=='+ '+t('nav_observations')).invoke()
                window.update()
                tables=[w for w in walk(workspace.page) if isinstance(w,ttk.Treeview)]
                self.assertEqual(len(tables),2)
                self.assertEqual([str(tables[0].item(i,'values')[1]) for i in tables[0].get_children()],['40','30'])
                self.assertEqual(tables[1].item(tables[1].get_children()[0],'values')[1],'Fictional leaves')
            finally:window.destroy()

    def test_saved_callback_keeps_origin_and_never_jumps_to_previous_plant(self):
        with ExitStack() as stack:
            env=self.fixture(stack);window,workspace=self.workspace(env)
            try:
                workspace.water();callback=env['ouvrir_arrosage_plante'].call_args.kwargs['on_saved']
                workspace.move(1);callback(1,77)
                self.assertEqual(workspace.selection.current,2);self.assertIn('Fictional Jade',workspace.notice.get())
                env['ouvrir_arrosage_plante'].assert_called_once()
            finally:window.destroy()

    def test_committed_watering_is_confirmed_even_if_refresh_fails(self):
        tree=ast.parse((ROOT/'_app/interface.py').read_text(encoding='utf-8'))
        code=ast.Module(body=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='ouvrir_arrosage_plante'],type_ignores=[])
        from tkinter import messagebox
        db=SimpleNamespace(enregistrer_arrosage_plante=Mock(return_value=77),get_dernier_arrosage=Mock(return_value=None),rappel_a_conserver_pour_complement=Mock(return_value=None),enregistrer_collecte_prioritaire=Mock(side_effect=[11,12]))
        status=tk.StringVar(master=self.root);saved=Mock()
        env={**history_palette(False),'tk':tk,'ttk':ttk,'root':self.root,'t':t,'messagebox':messagebox,'database':db,'datetime':datetime,'timedelta':timedelta,'os':os,
             'code_etat_sante_depuis_libelle':lambda value:'inconnu','status_var':status,'actualiser_interface':Mock(side_effect=OSError('fictional refresh')),
             'analyser_apres_arrosage':Mock(side_effect=OSError('fictional analysis')),'lancer_collecte_prioritaire_apres_arrosage':Mock()}
        exec(compile(code,'real_watering_dialog','exec'),env);env['ouvrir_arrosage_plante'](2,'Fictional HA',on_saved=saved)
        dialog=next(w for w in self.root.winfo_children() if isinstance(w,tk.Toplevel))
        try:
            entry=next(w for w in walk(dialog) if isinstance(w,tk.Entry) and not isinstance(w,ttk.Combobox));entry.insert(0,'40')
            button=next(w for w in walk(dialog) if isinstance(w,tk.Button) and w.cget('text')==t('save'))
            with patch.object(messagebox,'askyesno',return_value=True),patch('watering_schedule.prepare_session_requests',return_value={'immediate':11,'slots':{}}):button.invoke()
            db.enregistrer_arrosage_plante.assert_called_once();saved.assert_called_once_with(2,77)
            self.assertIn(t('nav_saved_refresh_pending'),status.get())
        finally:
            if dialog.winfo_exists():dialog.destroy()

    def test_zero_light_policy_can_be_enabled_and_disabled_without_deleting_rows(self):
        import tempfile
        from pathlib import Path
        from contextlib import closing
        with tempfile.TemporaryDirectory() as d, ExitStack() as stack:
            env=self.fixture(stack)
            path=Path(d)/'fixture.sqlite'
            with closing(sqlite3.connect(path)) as db:
                db.executescript('CREATE TABLE capteurs(id INTEGER,plante_id INTEGER,actif INTEGER); CREATE TABLE mesures(id INTEGER,date_heure TEXT,temperature REAL,humidite REAL,luminosite REAL,conductivite REAL,donnees_brutes TEXT,capteur_id INTEGER);')
                db.execute('INSERT INTO capteurs VALUES(7,1,1)');db.execute('INSERT INTO mesures VALUES(1,?,22,18,0,52,NULL,7)',(datetime.now().isoformat(),));db.commit()
            stack.enter_context(patch.object(database,'get_connection',side_effect=lambda:sqlite3.connect(path)))
            stack.enter_context(patch.object(database,'get_capteurs',return_value=[(7,'Fictional','addr',1,'Plant',None,None,None,1,None)]))
            window,workspace=self.workspace(env)
            try:
                workspace.show('history');window.update()
                check=next(w for w in walk(workspace.page) if isinstance(w,tk.Checkbutton) and '0 lux' in str(w.cget('text')))
                check.invoke();window.update()
                with closing(sqlite3.connect(path)) as db:
                    self.assertEqual(db.execute('SELECT enabled FROM light_zero_policy_v1 WHERE sensor_id=7').fetchone()[0],1)
                    self.assertEqual(db.execute('SELECT luminosite,humidite FROM mesures WHERE id=1').fetchone(),(0,18))
                check.invoke();window.update()
                with closing(sqlite3.connect(path)) as db:self.assertEqual(db.execute('SELECT enabled FROM light_zero_policy_v1 WHERE sensor_id=7').fetchone()[0],0)
            finally:window.destroy()
