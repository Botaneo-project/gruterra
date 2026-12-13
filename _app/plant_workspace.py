"""Plant browsing inside the main window; views reuse existing components."""
import tkinter as tk
from tkinter import ttk,messagebox
from plant_navigation import Selection
from i18n import traduire_courant as t


class EmbeddedView(tk.Frame):
    """Existing view geometry belongs to the main window when embedded."""
    _gruterra_data_view=True
    def title(self,*args):pass
    def geometry(self,*args):pass
    def minsize(self,*args):pass
    def transient(self,*args):pass
    def deiconify(self):pass


class Workspace(tk.Frame):
    def __init__(self,parent,env,on_close,*,state=None):
        super().__init__(parent,bg=env['BG'])
        state=state or {}
        self.env=env;self.on_close=on_close;self.selection=Selection();self.page=None;self.rows=[];self.light_state={};self.sensor_state={}
        self.selection.current=state.get('plant')
        self.selection.view=state.get('view','summary') if state.get('view','summary') in ('summary','history','light','watering','sensors','photos') else 'summary'
        self.selection.history.update(state.get('history',{}));self.light_state.update(state.get('light',{}));self.sensor_state.update(state.get('sensors',{}))
        self._scroll_positions={};self._rendered_key=None
        self.restoring=False;self.accepted_filters={};self.accepted_search=state.get('search','')
        self._gruterra_data_view=True
        self.search=tk.StringVar(value=state.get('search',''));self.chrome=tk.Frame(self,bg=env['CARD']);self.chrome.pack(fill='x')
        top=tk.Frame(self.chrome,bg=env['CARD']);top.pack(fill='x',padx=12,pady=8)
        self.button(top,t('nav_home'),on_close).pack(side='left',padx=(0,8))
        tk.Label(top,text=t('plants'),bg=env['CARD'],fg=env['TEXT'],font=('Segoe UI',15,'bold')).pack(side='left')
        self.water_button=self.button(top,t('nav_record_water'),self.water);self.water_button.pack(side='right')
        filters=tk.Frame(self.chrome,bg=env['CARD']);filters.pack(fill='x',padx=12)
        tk.Label(filters,text=t('nav_search'),bg=env['CARD'],fg=env['TEXT']).pack(side='left')
        entry=tk.Entry(filters,textvariable=self.search,bg=env['BG'],fg=env['TEXT'],insertbackground=env['TEXT']);entry.pack(side='left',fill='x',expand=True,padx=8)
        self.search.trace_add('write',lambda *args:self.refresh())
        self.button(filters,t('reset'),self.reset_filters).pack(side='right')
        sourcebar=tk.Frame(self.chrome,bg=env['CARD']);sourcebar.pack(fill='x',padx=12,pady=4)
        self.source_values=('Toutes','Avec capteur','Sans capteur')
        self.source=ttk.Combobox(sourcebar,state='readonly',values=[t('nav_source_all'),t('nav_source_with'),t('nav_source_without')],width=22)
        initial=env['filtre_capteur_var'].get() if 'filtre_capteur_var' in env else 'Toutes'
        self.source.current(self.source_values.index(initial) if initial in self.source_values else 0);self.source.pack(side='left')
        def filter_source(event=None):
            if 'filtre_capteur_var' in env:env['filtre_capteur_var'].set(self.source_values[self.source.current()])
            self.refresh()
        self.source.bind('<<ComboboxSelected>>',filter_source)
        self.watch=tk.BooleanVar(value='filtre_attention_var' in env and env['filtre_attention_var'].get()==t('decision_watch'))
        def filter_watch():
            if 'filtre_attention_var' in env:env['filtre_attention_var'].set(t('decision_watch') if self.watch.get() else 'Toutes')
            self.refresh()
        tk.Checkbutton(sourcebar,text=t('decision_watch'),variable=self.watch,command=filter_watch,bg=env['CARD'],fg=env['TEXT'],selectcolor=env['BG'],activebackground=env['CARD'],activeforeground=env['TEXT']).pack(side='left',padx=8)
        self.nav=tk.Frame(self.chrome,bg=env['CARD']);self.nav.pack(fill='x',padx=12,pady=8)
        self.previous=self.button(self.nav,t('nav_previous'),lambda:self.move(-1));self.previous.pack(side='left')
        self.choice=ttk.Combobox(self.nav,state='readonly');self.choice.pack(side='left',fill='x',expand=True,padx=8)
        self.choice.bind('<<ComboboxSelected>>',self.choose)
        self.next=self.button(self.nav,t('nav_next'),lambda:self.move(1));self.next.pack(side='left')
        self.counter=tk.Label(self.nav,bg=env['CARD'],fg=env['TEXT']);self.counter.pack(side='left',padx=8)
        self.tabs=tk.Frame(self.chrome,bg=env['CARD']);self.tabs.pack(fill='x',padx=12,pady=(0,6));self.tab_buttons={}
        for key in ('summary','history','light','watering','sensors','photos'):
            button=self.button(self.tabs,t('nav_view_'+key),lambda view=key:self.show(view))
            button.pack(side='left',padx=(0,6));self.tab_buttons[key]=button
        from ui_action_flow import reflow_actions
        reflow_actions(self.tabs)
        self.notice=tk.StringVar()
        notice_label=tk.Label(self.chrome,textvariable=self.notice,bg=env['CARD'],fg=env['TEXT'],anchor='w',justify='left')
        notice_label.pack(fill='x',padx=12)
        notice_label.bind('<Configure>',lambda event:notice_label.configure(wraplength=max(160,event.width-12)))
        self.body=tk.Frame(self,bg=env['BG']);self.body.pack(fill='both',expand=True)
        self.body.pack_propagate(False)
        self.bind('<<GruterraDataChanged>>',lambda event:self.refresh(preserve_view=True),add='+')
        self.theme_snapshot=self.palette()
        self.chrome_words={key:t(key) for key in ('nav_home','plants','nav_record_water','nav_search','reset','decision_watch','nav_previous','nav_next',*(f'nav_view_{v}' for v in self.tab_buttons))}
        from meteo_nappes import harmoniser
        for selector in (self.source,self.choice):harmoniser(selector,self.palette())
        self.refresh()

    def button(self,parent,text,command):
        return tk.Button(parent,text=text,command=command,bg=self.env['BG'],fg=self.env['TEXT'],activebackground=self.env['LIGHT_BLUE'],activeforeground=self.env['TEXT'],relief='solid',borderwidth=1,padx=10,pady=5)

    def can_leave(self):
        if self.page is not None and callable(getattr(self.page,'can_leave',None)):
            return self.page.can_leave()
        return True

    def snapshot(self):
        return {'plant':self.selection.current,'view':self.selection.view,'search':self.search.get(),
                'history':dict(self.selection.history),'light':dict(self.light_state),'sensors':dict(self.sensor_state)}

    def filter_values(self):
        return {key:self.env[key].get() for key in ('filtre_capteur_var','filtre_attention_var','filtre_zone_var','filtre_piece_var') if key in self.env}

    def sync_filter_controls(self):
        value=self.env['filtre_capteur_var'].get() if 'filtre_capteur_var' in self.env else 'Toutes'
        self.source.current(self.source_values.index(value) if value in self.source_values else 0)
        self.watch.set('filtre_attention_var' in self.env and self.env['filtre_attention_var'].get()==t('decision_watch'))

    def reset_filters(self):
        if not self.can_leave():return
        self.restoring=True
        try:
            self.search.set('')
            for key in self.filter_values():self.env[key].set('Toutes')
            self.sync_filter_controls()
        finally:self.restoring=False
        self.refresh(confirmed=True)

    def refresh(self,preserve_view=False,confirmed=False):
        if self.restoring:return
        theme_changed=self.palette()!=self.theme_snapshot
        language_changed=self.chrome_words['nav_home']!=t('nav_home')
        if language_changed:
            words={old:t(key) for key,old in self.chrome_words.items()}
            for widget in self.descendants():
                try:
                    text=widget.cget('text')
                    if text in words:widget.configure(text=words[text])
                except tk.TclError:pass
            source_index=self.source.current()
            self.source.configure(values=[t('nav_source_all'),t('nav_source_with'),t('nav_source_without')]);self.source.current(max(0,source_index))
            self.chrome_words={key:t(key) for key in self.chrome_words}
        if theme_changed:
            old=self.theme_snapshot;new=self.palette()
            replacements={value:new[key] for key,value in old.items() if key in new}
            for widget in (self,*tuple(self.descendants())):
                for option in ('background','foreground','activebackground','activeforeground','selectcolor','insertbackground','highlightbackground'):
                    try:
                        value=str(widget.cget(option))
                        if value in replacements:widget.configure(**{option:replacements[value]})
                    except tk.TclError:pass
            self.theme_snapshot=new
            from meteo_nappes import harmoniser
            for selector in (self.source,self.choice):harmoniser(selector,new)
        if not preserve_view and not confirmed and not self.can_leave():
            self.restoring=True
            try:
                self.search.set(self.accepted_search)
                for key,value in self.accepted_filters.items():self.env[key].set(value)
                self.sync_filter_controls()
            finally:self.restoring=False
            return
        query=self.search.get().casefold().strip()
        rows=self.env['database'].get_plantes()
        previous=self.selection.current
        candidates=[p for p in rows if self.env['plante_passe_filtres'](p) and (not query or query in ' '.join(str(v or '') for v in p[1:]).casefold())]
        # A background update must not discard an unsaved lighting schedule.
        if preserve_view and self.selection.view not in ('summary','watering') and previous is not None:
            unsaved=bool(self.page is not None and callable(getattr(self.page,'has_unsaved',None)) and self.page.has_unsaved())
            if (theme_changed or language_changed) and not unsaved:
                self.rows=candidates;self.selection.update([p[0] for p in self.rows]);self.render();return
            if (theme_changed or language_changed) and unsaved:self.notice.set(t('nav_appearance_pending'))
            if previous in [p[0] for p in candidates]:
                self.rows=candidates;self.selection.update([p[0] for p in self.rows]);self.update_navigation()
            else:
                self.notice.set(t('nav_collection_changed'))
            return
        self.rows=candidates
        self.accepted_search=self.search.get();self.accepted_filters=self.filter_values();self.sync_filter_controls()
        self.selection.update([p[0] for p in self.rows]);self.render()

    def descendants(self):
        def visit(parent):
            for child in parent.winfo_children():
                yield child
                yield from visit(child)
        yield from visit(self)

    def move(self,delta):
        if self.can_leave() and self.selection.move(delta):self.notice.set('');self.render()

    def choose(self,event=None):
        index=self.choice.current()
        if not 0<=index<len(self.rows):return
        if self.can_leave():self.selection.current=self.rows[index][0];self.notice.set('');self.render()
        else:self.choice.current(self.selection.ids.index(self.selection.current))

    def show(self,view):
        if self.can_leave():self.selection.view=view;self.notice.set('');self.render()

    def render(self):
        old_canvas=getattr(self.page,'_gruterra_scroll_canvas',None)
        if old_canvas is not None and self._rendered_key is not None:
            try:self._scroll_positions[self._rendered_key]=max(0,old_canvas.canvasy(0))
            except tk.TclError:pass
        self._rendered_key=(self.selection.current,self.selection.view)
        if self.page is not None:self.page.destroy()
        self.page=EmbeddedView(self.body,bg=self.env['BG']);self.page.pack(fill='both',expand=True)
        self.update_navigation()
        selected=self.selection.current
        index=self.selection.ids.index(selected) if selected in self.selection.ids else -1
        for key,button in self.tab_buttons.items():button.configure(bg=self.env['LIGHT_BLUE'] if key==self.selection.view else self.env['BG'])
        if selected is None:
            tk.Label(self.page,text=t('no_plant_filters'),bg=self.env['BG'],fg=self.env['TEXT']).pack(pady=30);return
        plant=self.rows[index];view=self.selection.view
        if view=='history':
            from vue_historique import ouvrir_historique
            ouvrir_historique(self.page,selected,self.env['synchroniser'],host=self.page,navigation_state=self.selection.history,on_close=lambda:self.show('summary'),on_lighting=lambda:self.show('light'),palette=self.palette())
        elif view=='light':
            from light_window_ui import open_window
            open_window(self.page,selected,self.palette(),host=self.page,on_close=lambda:self.show('summary'),navigation_state=self.light_state)
        elif view=='sensors':
            from home_assistant_dashboard import open_window
            from ui_scroll_form import create
            # The existing connected-sensor view remains distinct from Mi Flora.
            open_window(self.page,self.palette(),plant_id=selected,host=self.page,on_close=lambda:self.show('summary'),navigation_state=self.sensor_state)
        elif view=='photos':
            from plant_photo_ui import open_window
            open_window(self.page,selected,self.palette(),host=self.page,on_close=lambda:self.show('summary'))
        elif view=='summary':
            from vue_historique import ouvrir_historique
            ouvrir_historique(self.page,selected,self.env['synchroniser'],host=self.page,navigation_state=self.selection.history,overview=True,palette=self.palette())
            body=self.page.overview_body
            header=tk.Frame(body,bg=self.env['BG'])
            header.pack(fill='x',before=self.page.overview_filters,padx=18,pady=6)
            tk.Label(header,text=plant[1],bg=self.env['BG'],fg=self.env['TEXT'],font=('Segoe UI',16,'bold')).pack(anchor='w')
            self.watering_brief(header,selected)
            copy_row=tk.Frame(header,bg=self.env['BG']);copy_row.pack(fill='x',pady=(4,2))
            copy_notice=tk.StringVar()
            def copy_summary(pid=selected):
                try:
                    ok=self.env['copier_analyse_plante'](pid)
                except Exception:
                    ok=False
                copy_notice.set(t('plant_summary_copied') if ok else t('plant_summary_copy_failed'))
            self.button(copy_row,t('copy_plant_analysis'),copy_summary).pack(side='left')
            tk.Label(copy_row,textvariable=copy_notice,bg=self.env['BG'],fg=self.env['TEXT'],anchor='w').pack(side='left',padx=8)
            alert=self.env.get('alerte_principale_plante',lambda pid:None)(selected)
            if alert:
                label=tk.Label(header,text=alert['titre']+' — '+alert['detail'],bg=alert.get('fond',self.env['CARD']),fg=alert.get('couleur',self.env['TEXT']),anchor='w',justify='left')
                label.pack(fill='x',pady=4)
                label.bind('<Configure>',lambda event:label.configure(wraplength=max(160,event.width-16)))
            self.fold(body,t('nav_details'),lambda panel:self.summary(panel,plant))
            def environmental_history(panel,pid=selected,name=plant[1]):
                from netatmo_environment_ui import open_panel
                open_panel(panel,pid,name,self.palette())
            self.fold(body,t('environment_title'),environmental_history)
            def cycle_context(panel,pid=selected,name=plant[1]):
                from seasonal_panel import open_panel
                from botaneo_config import DATA_DIR,CONFIG_DIR,DEMO_MODE
                open_panel(panel,pid,name,self.palette(),db_path=self.env['database'].DB_PATH,
                           weather_path=DATA_DIR/'netatmo_interieur_export.sqlite3',
                           schedule_path=CONFIG_DIR/'light-schedules.json',demo=DEMO_MODE,
                           on_layout=lambda:self.bind_scrolling(self.page))
            self.fold(body,t('season_title'),cycle_context)
        else:
            from ui_scroll_form import create
            body,footer=create(self.page,self.palette())
            if view=='watering':
                tk.Label(body,text=t('watering_actions_help'),bg=self.env['BG'],fg=self.env['TEXT'],justify='left',wraplength=650).pack(fill='x',padx=20,pady=6)
                self.watering_brief(body,selected)
                self.button(body,t('nav_record_water'),self.water).pack(anchor='w',padx=20,pady=8)
                def pump_followup(panel,pid=selected):
                    from pump_ui import open_panel
                    open_panel(panel,pid,self.palette(),self.env['database'])
                self.fold(body,t('pump_title'),pump_followup)
                self.watering_tables(body,selected)
        page=self.page
        key=self._rendered_key
        def restore_scroll():
            if not self.winfo_exists() or self.page is not page:return
            canvas=getattr(page,'_gruterra_scroll_canvas',None)
            if canvas is None:return
            try:
                region=canvas.bbox('all')
                if region and region[3]>region[1]:
                    canvas.yview_moveto(self._scroll_positions.get(key,0)/(region[3]-region[1]))
            except tk.TclError:pass
        page.after_idle(lambda:page.after_idle(restore_scroll) if page.winfo_exists() else None)
        self.bind_scrolling(self.page)

    def update_navigation(self):
        from collections import Counter
        counts=Counter(p[1] for p in self.rows)
        labels=[p[1] if counts[p[1]]==1 else p[1]+' · '+str(p[3] or p[4] or '')+' · #'+str(p[0]) for p in self.rows]
        self.choice.configure(values=labels)
        index=self.selection.ids.index(self.selection.current) if self.selection.current in self.selection.ids else -1
        if index>=0:self.choice.current(index)
        else:self.choice.set('')
        self.previous.configure(state='normal' if index>0 else 'disabled')
        self.next.configure(state='normal' if 0<=index<len(self.rows)-1 else 'disabled')
        self.water_button.configure(state='normal' if index>=0 else 'disabled')
        self.counter.configure(text=f'{index+1 if index>=0 else 0} / {len(self.rows)}')

    def watering_tables(self,body,pid):
        from ui_scroll_form import create_table
        from ui_table_copy import attach
        from meteo_nappes import harmoniser
        def table(title,columns,headings,rows):
            tk.Label(body,text=title,bg=self.env['BG'],fg=self.env['TEXT'],font=('Segoe UI',11,'bold')).pack(anchor='w',padx=18,pady=(12,4))
            if not rows:
                tk.Label(body,text=t('nav_empty_events'),bg=self.env['BG'],fg=self.env['TEXT']).pack(anchor='w',padx=18,pady=4)
                return
            view=create_table(body,self.palette(),columns=columns,height=min(7,max(1,len(rows))),padx=18,pady=4)
            for key,label in zip(columns,headings):view.heading(key,text=label);view.column(key,width=160,minwidth=90)
            for row in rows:view.insert('','end',values=row)
            harmoniser(view,self.palette());attach(view,columns,self.palette())
            return view
            if not rows:tk.Label(body,text=t('nav_empty_events'),bg=self.env['BG'],fg=self.env['TEXT']).pack(anchor='w',padx=18,pady=4)
        waterings=self.env['database'].get_arrosages_plante(pid,limite=100)
        sessions=self.env['database'].construire_sessions_arrosage(waterings)
        if sessions:
            tk.Label(body,text=t('nav_watering_sessions'),bg=self.env['BG'],fg=self.env['TEXT'],font=('Segoe UI',11,'bold')).pack(anchor='w',padx=18,pady=(12,4))
            info=tk.Label(body,text=t('nav_watering_session_rule'),bg=self.env['BG'],fg=self.env['TEXT'],anchor='w',justify='left')
            info.pack(fill='x',padx=18,pady=(0,4))
            info.bind('<Configure>',lambda event:info.configure(wraplength=max(160,event.width-12)))
            for session in reversed(sessions[-5:]):
                total=session['quantite_totale_ml']
                volume=f'{total:g} ml' if total is not None else t('quantity_not_specified')
                text=t('nav_watering_session_entry').format(date=self.env['formater_date'](session['date_debut'].isoformat()),volume=volume,count=len(session['apports']))
                tk.Label(body,text=text,bg=self.env['BG'],fg=self.env['TEXT'],anchor='w').pack(fill='x',padx=18,pady=2)
        water_table=table(t('nav_watering_fractions'),('date','volume','water','note'),(t('nav_event_date'),t('quantity_ml'),t('water_type'),t('comment')),
              [(self.env['formater_date'](r[2]),f'{r[3]:g}' if r[3] is not None else '—',r[8] or '—',r[7] or '') for r in waterings])
        if water_table is not None:
            context=tk.StringVar(value=t('watering_select_hint'))
            label=tk.Label(body,textvariable=context,bg=self.env['BG'],fg=self.env['TEXT'],anchor='w',justify='left')
            label.pack(fill='x',padx=18,pady=4)
            label.bind('<Configure>',lambda event:label.configure(wraplength=max(160,event.width-12)))
            def target():
                selection=water_table.selection()
                if len(selection)!=1:return None
                index=water_table.index(selection[0])
                return waterings[index] if 0<=index<len(waterings) else None
            def complete(event=None):
                row=target()
                if row is None:return
                from watering_observations import open_editor
                open_editor(self.winfo_toplevel(),pid,self.palette(),on_saved=lambda:self.refresh(preserve_view=True),watering_id=row[0])
            edit=self.button(body,t('nav_complete_water'),complete)
            edit.configure(state='disabled');edit.pack(anchor='w',padx=18,pady=6)
            def selected(event=None):
                row=target();edit.configure(state='normal' if row else 'disabled')
                context.set(t('watering_selected_context').format(date=self.env['formater_date'](row[2]),volume=f'{row[3]:g}' if row[3] is not None else '—') if row else t('watering_select_hint'))
            water_table.configure(selectmode='browse')
            water_table.bind('<<TreeviewSelect>>',selected)
            def double_click(event):
                item=water_table.identify_row(event.y)
                if item:water_table.selection_set(item);selected();complete()
            water_table.bind('<Double-1>',double_click)
            water_table.bind('<Return>',complete)
        records=self.env['database'].get_journal_plante(pid,limite=100)
        def observations(panel):
            # Use the same table helper with a local target, no empty giant table.
            nonlocal body
            original=body;body=panel
            try:
                table(t('nav_observations'),('date','title','note'),(t('nav_event_date'),t('nav_event_title'),t('comment')),
                      [(self.env['formater_date'](r[2]),r[4],r[5]) for r in records])
            finally:body=original
        self.fold(body,t('nav_observations'),observations)

    def fold(self,body,title,build):
        frame=tk.Frame(body,bg=self.env['BG']);frame.pack(fill='x',padx=18,pady=6)
        panel=tk.Frame(frame,bg=self.env['BG']);loaded=False
        def toggle():
            nonlocal loaded
            if panel.winfo_manager():
                panel.pack_forget();button.configure(text='+ '+title)
            else:
                if not loaded:build(panel);loaded=True
                panel.pack(fill='x');button.configure(text='− '+title)
                self.bind_scrolling(self.page)
        button=self.button(frame,'+ '+title,toggle);button.pack(anchor='w')

    def watering_brief(self,body,pid):
        rows=self.env['database'].get_arrosages_plante(pid,limite=1)
        session=self.env['database'].get_derniere_session_arrosage(pid)
        text=t('nav_empty_events')
        if session and session.get('fractionnee'):
            total=session.get('quantite_totale_ml')
            volume=f'{total:g} ml' if total is not None else t('quantity_not_specified')
            text=t('nav_last_watering_session').format(date=self.env['formater_date'](session['date_debut'].isoformat()),volume=volume,count=len(session['apports']))
        elif rows:
            row=rows[0]
            text=t('nav_last_water').format(date=self.env['formater_date'](row[2]),volume=f'{row[3]:g}' if row[3] is not None else '—')
        label=tk.Label(body,text=text,bg=self.env['BG'],fg=self.env['TEXT'],anchor='w',justify='left')
        label.pack(fill='x',padx=18,pady=6)
        label.bind('<Configure>',lambda event:label.configure(wraplength=max(160,event.width-16)))
        if session:
            try:
                from datetime import datetime
                from services.suivi_arrosage_alertes import observer_session, retour_durable
                sensors=[c for c in self.env['database'].get_capteurs() if c[3]==pid and c[8]]
                if len(sensors)==1:
                    sensor=sensors[0]
                    observations=self.env['database'].get_mesures_capteur(sensor[0],limite=-1)
                    now=datetime.now()
                    state=retour_durable(observer_session(session,observations,sensor[0],now),now)
                    text=t('watering_return_'+state['state'])
                    if state.get('baseline') and state.get('latest'):
                        text=text.format(before=f"{state['baseline'][1]:g}",latest=f"{state['latest'][1]:g}",date=state['latest'][0].strftime('%d/%m %H:%M'))
                    result=tk.Label(body,text=text,bg=self.env['BG'],fg=self.env['TEXT'],anchor='w',justify='left')
                    result.pack(fill='x',padx=18,pady=(0,6))
                    result.bind('<Configure>',lambda event:result.configure(wraplength=max(160,event.width-16)))
            except Exception:
                # An unavailable optional analysis must not block plant navigation.
                pass
        if session:
            try:
                from watering_schedule import checkpoints_status
                followups=checkpoints_status(pid,session['dernier'][0])
                slots={'post_arrosage_10min':'+10 min','post_arrosage_30min':'+30 min','post_arrosage_60min':'+1 h'}
                known={'en_attente','en_cours','reussie','echec','manquee','sans_capteur'}
                if followups:
                    values=[slots.get(reason,reason)+' : '+t('watering_followup_state_'+(status if status in known else 'unknown')) for reason,status,due in followups]
                    follow=tk.Label(body,text=t('watering_followup_states').format(states=' · '.join(values)),bg=self.env['BG'],fg=self.env['TEXT'],anchor='w',justify='left')
                    follow.pack(fill='x',padx=18,pady=(0,6))
                    follow.bind('<Configure>',lambda event:follow.configure(wraplength=max(160,event.width-16)))
            except Exception:
                # A missing optional follow-up table must not block plant viewing.
                pass

    def summary(self,body,plant):
        palette=self.palette();pid=plant[0]
        def line(text,bold=False):
            label=tk.Label(body,text=text,bg=palette['BG'],fg=palette['TEXT'],anchor='w',justify='left',font=('Segoe UI',12 if bold else 10,'bold' if bold else 'normal'))
            label.pack(fill='x',padx=18,pady=5);label.bind('<Configure>',lambda event:label.configure(wraplength=max(160,event.width-16)))
        line(plant[1],True)
        line(' · '.join(str(x) for x in plant[2:] if x))
        latest=self.env['obtenir_derniere_mesure'](pid)
        if latest:
            sensor=self.env['database'].get_capteur(latest[7])
            source=sensor[1] if sensor else str(latest[7])
            line(t('nav_local_source').format(source=source,date=self.env['formater_date'](latest[1])),True)
            line(self.env['etat_fraicheur_mesure'](latest[1])[0])
            for key,index,unit in (('series_light_choice',4,'lux'),('series_moisture_choice',3,'%'),('series_temperature_title',2,'°C'),('series_conductivity_title',5,'µS/cm')):
                value=f'{latest[index]:g} {unit}' if latest[index] is not None else '—'
                line(t(key)+' : '+value)
        else:line(t('nav_no_local_readings'))
        from home_assistant_summary import load_summary,metric_line,device_label
        snapshot=load_summary()
        if not snapshot.get('ok'):line(t('ha_view_failed'))
        else:
            devices=[d for d in snapshot.get('devices',[]) if d.get('plant_id')==pid]
            for device in devices:
                line(t('nav_connected_source')+' · '+device_label({**device,'plant_name':plant[1]}),True)
                for metric in device['metrics']:line(metric_line(metric))
            if not devices:line(t('nav_no_connected_source'))
        self.env['afficher_resume_arrosage'](body,pid)
        self.button(body,t('plant_health_button'),lambda:self.env['ouvrir_evaluation_sante_plante'](pid,plant[1])).pack(anchor='w',padx=18,pady=8)

    def palette(self):
        return {key:self.env[key] for key in ('BG','CARD','TEXT','SECONDARY','BORDER','BLUE','LIGHT_BLUE','GREEN','LIGHT_GREEN','ORANGE','RED')}

    def bind_scrolling(self,page):
        # Frame ancestors are absent from Tk bindtags. Add the view tag locally,
        # never bind_all; native scrolling controls retain their own handling.
        tag=str(page)
        def visit(widget):
            if widget.winfo_toplevel()!=self.winfo_toplevel():return
            tags=widget.bindtags()
            if widget is not page and tag not in tags:widget.bindtags(tags[:-1]+(tag,)+tags[-1:])
            for child in widget.winfo_children():visit(child)
        visit(page)

    def water(self):
        pid=self.selection.current
        plant=next((p for p in self.rows if p[0]==pid),None)
        if not plant:return
        try:exists=self.env['database'].get_plante(pid) is not None
        except Exception:exists=False
        if not exists:self.notice.set(t('nav_collection_changed'));return
        def saved(origin,watering_id):
            if not self.winfo_exists():return
            self.notice.set(t('nav_watering_confirmed').format(plant=plant[1]))
            if self.selection.current==origin:self.refresh(preserve_view=True)
            self.focus_set()
        self.env['ouvrir_arrosage_plante'](pid,plant[1],on_saved=saved)
