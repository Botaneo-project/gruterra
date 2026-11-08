"""Opt-in local pump follow-up: no control, scheduling commands or network."""
import sqlite3
import tkinter as tk
from tkinter import ttk
from contextlib import closing
from datetime import datetime
from i18n import traduire_courant as t
from services.suivi_pompe import load_profile,save_profile,evaluate_profile


def open_panel(parent,plant_id,palette,database):
    bg=palette['BG'];fg=palette['TEXT']
    def label(text):
        widget=tk.Label(parent,text=text,bg=bg,fg=fg,anchor='w',justify='left',wraplength=650)
        widget.pack(fill='x',padx=8,pady=3);return widget
    label(t('pump_explain'))
    enabled=tk.BooleanVar(master=parent,value=False)
    tk.Checkbutton(parent,text=t('pump_enable'),variable=enabled,bg=bg,fg=fg,selectcolor=bg,activebackground=bg,activeforeground=fg).pack(anchor='w',padx=8)
    label(t('pump_first'))
    first=tk.Entry(parent,bg=palette['CARD'],fg=fg,insertbackground=fg);first.pack(anchor='w',fill='x',padx=8)
    label(t('pump_interval'))
    interval=tk.Entry(parent,bg=palette['CARD'],fg=fg,insertbackground=fg);interval.pack(anchor='w',fill='x',padx=8)
    label(t('pump_sensor'))
    select=ttk.Combobox(parent,state='readonly');select.pack(fill='x',padx=8)
    try:
        from meteo_nappes import harmoniser
        harmoniser(select,palette)
    except (ImportError,ValueError,KeyError,tk.TclError):pass
    notice=tk.StringVar(master=parent);status=tk.Label(parent,textvariable=notice,bg=bg,fg=fg,anchor='w',justify='left',wraplength=650);status.pack(fill='x',padx=8,pady=5)
    try:
        sensors=[c for c in database.get_capteurs() if c[3]==plant_id and c[8]]
        select.configure(values=[c[1] for c in sensors])
        with closing(database.get_connection()) as db:profile=load_profile(db,plant_id)
        if profile.get('interval_days'):
            enabled.set(profile['enabled'])
            if profile.get('first'):first.insert(0,profile['first'].replace('T',' '))
            interval.insert(0,str(profile['interval_days']))
            index=next((i for i,c in enumerate(sensors) if c[0]==profile['sensor_id']),None)
            if index is not None:select.current(index)
        def refresh():
            result=evaluate_profile(database,plant_id,datetime.now())
            text=t('pump_status_'+result['state'])
            if result.get('candidate'):
                c=result['candidate'];fmt=lambda p:p[0].strftime('%d/%m/%Y %H:%M')
                text=text.format(before=fmt(c['baseline']),after=fmt(c['first_high']),confirm=fmt(c['confirmed']),low=f"{c['baseline'][1]:g}",high=f"{c['first_high'][1]:g}")
                text+=' '+t('pump_candidate_projection').format(date=result['indicative_date'].strftime('%d/%m/%Y'))
            if result.get('expected_at'):text+=' '+t('pump_expected').format(date=result['expected_at'].strftime('%d/%m/%Y %H:%M'))
            notice.set(text)
        def save():
            try:
                if not enabled.get():profile={'enabled':False}
                else:
                    ix=select.current()
                    if ix<0:raise ValueError('sensor')
                    profile={'enabled':True,'first':first.get().strip().replace(' ','T') or None,'interval_days':int(interval.get()),'sensor_id':sensors[ix][0]}
                with closing(database.get_connection()) as db:save_profile(db,plant_id,profile)
                refresh()
            except (ValueError,TypeError,sqlite3.Error,OSError):notice.set(t('pump_invalid'))
        tk.Button(parent,text=t('pump_save'),command=save,bg=palette['CARD'],fg=fg).pack(anchor='w',padx=8,pady=5)
        refresh()
    except (ValueError,TypeError,sqlite3.Error,OSError):
        notice.set(t('pump_status_insufficient'))
