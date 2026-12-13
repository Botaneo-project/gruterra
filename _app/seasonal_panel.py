"""Embedded descriptive report. Reads only, no collection or watering commands."""
from datetime import datetime,timedelta,timezone
from pathlib import Path
from queue import Queue
from threading import Thread
import math
import tkinter as tk
from tkinter import ttk
from i18n import traduire_courant as t
from ui_async_result import deliver

def load_report(db_path,weather_path,schedule_path,plant_id,plant_name,days,*,demo=False,now=None):
    if demo:
        from seasonal_analysis.demo import example
        return example()
    if type(days) is not int or days not in (120,365):raise ValueError('invalid_period')
    from seasonal_analysis.reader import read_plant
    from seasonal_analysis.core import describe
    from seasonal_analysis.context import optional_context,enrich
    end=now or datetime.now(timezone.utc)
    if end.tzinfo is None:raise ValueError('explicit_time_required')
    start=end-timedelta(days=days)
    data=read_plant(db_path,plant_id)
    if data['plant']['name']!=plant_name:raise ValueError('plant_identity_changed')
    report=describe(data,start,end,end,'Europe/Paris')
    weather,schedule=optional_context(weather_path,schedule_path,plant_id,plant_name,start,end)
    return enrich(data,report,weather,schedule,start,end,'Europe/Paris')

def num(value):
    if type(value) not in (int,float) or not math.isfinite(value):return '—'
    return f'{value:.2f}'.rstrip('0').rstrip('.')

def stamp(value):
    if not value:return '—'
    from zoneinfo import ZoneInfo
    try:return datetime.fromisoformat(value.replace('Z','+00:00')).astimezone(ZoneInfo('Europe/Paris')).strftime('%d/%m/%Y %H:%M')
    except (ValueError,TypeError):return '—'

def vpd_plot(canvas,days,palette):
    """Observed daily points; missing days are never bridged."""
    from datetime import date
    canvas.delete('all');width=max(220,canvas.winfo_width());height=max(100,canvas.winfo_height())
    points=[]
    for row in days:
        v=row.get('vpd_kpa')
        if type(v) in (float,int) and math.isfinite(v) and v>=0 and row.get('points',0)>0:
            points.append((date.fromisoformat(row['day']),v))
    if not points:
        canvas.create_text(width/2,height/2,text=t('season_air_missing'),fill=palette['SECONDARY'],width=width-24);return
    points.sort();left=44;right=width-14;top=20;bottom=height-25
    maximum=max(.1,max(v for _,v in points)*1.12);span=max(1,(points[-1][0]-points[0][0]).days)
    for i in range(3):
        y=bottom-i*(bottom-top)/2
        canvas.create_line(left,y,right,y,fill=palette['BORDER'])
        canvas.create_text(left-6,y,text=f'{maximum*i/2:.1f}',anchor='e',fill=palette['SECONDARY'])
    canvas.create_text(left,7,text=t('season_vpd_axis'),anchor='w',fill=palette['TEXT'])
    previous=None
    for day,val in points:
        x=left+(day-points[0][0]).days/span*(right-left);y=bottom-val/maximum*(bottom-top)
        if previous and (day-previous[0]).days==1:canvas.create_line(previous[1],previous[2],x,y,fill=palette['BLUE'],width=2)
        canvas.create_oval(x-2,y-2,x+2,y+2,fill=palette['BLUE'],outline=palette['BLUE'])
        previous=(day,x,y)
    canvas.create_text(left,bottom+12,text=points[0][0].strftime('%d/%m'),anchor='w',fill=palette['TEXT'])
    canvas.create_text(right,bottom+12,text=points[-1][0].strftime('%d/%m'),anchor='e',fill=palette['TEXT'])

class Panel(tk.Frame):
    def __init__(self,parent,plant_id,plant_name,palette,*,db_path,weather_path,schedule_path,demo=False,on_layout=None,loader=load_report):
        super().__init__(parent,bg=palette['BG'])
        self.palette=palette;self.report=None;self.busy=False;self.loader=loader;self.on_layout=on_layout
        self.sources=(db_path,weather_path,schedule_path,plant_id,plant_name);self.demo=demo
        self.pack(fill='x');self.days=tk.StringVar(value='120');self.status=tk.StringVar(value=t('season_intro'))
        self.label(t('season_help'))
        controls=tk.Frame(self,bg=palette['BG']);controls.pack(fill='x',pady=6)
        self.period=ttk.Combobox(controls,textvariable=self.days,values=('120','365'),state='readonly',width=5);self.period.pack(side='left')
        tk.Label(controls,text=t('season_days'),bg=palette['BG'],fg=palette['TEXT']).pack(side='left',padx=5)
        self.calculate=tk.Button(controls,text=t('season_calculate'),command=self.start,bg=palette['CARD'],fg=palette['TEXT']);self.calculate.pack(side='left',padx=5)
        self.copy=tk.Button(self,text=t('season_copy'),command=self.copy_report,state='disabled',bg=palette['CARD'],fg=palette['TEXT']);self.copy.pack(anchor='w',pady=3)
        status=tk.Label(self,textvariable=self.status,bg=palette['BG'],fg=palette['SECONDARY'],anchor='w',justify='left');status.pack(fill='x',pady=4)
        status.bind('<Configure>',lambda e:status.configure(wraplength=max(120,e.width-8)))
        self.body=tk.Frame(self,bg=palette['BG']);self.body.pack(fill='x')

    def label(self,text,parent=None):
        w=tk.Label(parent or self,text=text,bg=self.palette['BG'],fg=self.palette['TEXT'],anchor='w',justify='left')
        w.pack(fill='x',pady=4);w.bind('<Configure>',lambda e:w.configure(wraplength=max(120,e.width-8)))
        return w

    def destroy(self):
        super().destroy()
        # Release Tcl variables on the UI thread, including during an active read.
        self.days=None;self.status=None

    def start(self):
        if self.busy:return
        self.busy=True;self.calculate.configure(state='disabled');self.period.configure(state='disabled');self.copy.configure(state='disabled')
        self.status.set(t('season_loading'));pending=Queue();days=int(self.days.get())
        loader=self.loader;sources=self.sources;demo=self.demo
        # Worker never calls Tk. It captures the current plant and isolated paths.
        def work():
            try:pending.put((True,loader(*sources,days,demo=demo)))
            except Exception:pending.put((False,None))  # no secrets or SQL in UI errors
        deliver(self,pending,self.finished)
        Thread(target=work,daemon=True).start()

    def finished(self,result):
        self.busy=False;self.calculate.configure(state='normal');self.period.configure(state='readonly')
        ok,report=result
        for child in self.body.winfo_children():child.destroy()
        self.report=report if ok else None
        if not ok:self.status.set(t('season_failed'));return
        self.status.set(t('season_asof').format(date=stamp(report['s0']['as_of'])));self.copy.configure(state='normal')
        self.render_report()
        if self.on_layout:self.on_layout()

    def render_report(self):
        r=self.report;p=self.palette;root=self.body
        if self.demo:self.label(t('season_demo'),root)
        self.label(t('season_confidence'),root)
        self.label(t('season_limits'),root)
        self.entries=[]
        for index,sensor in enumerate(r['s0']['sensors']):
            context=r['segments'][index]
            for c,x in zip(sensor['cycles'],context['cycles']):self.entries.append((sensor,c,x))
        if not self.entries:self.label(t('season_no_cycles'),root)
        else:
            holder=tk.Frame(root,bg=p['BG']);holder.pack(fill='x',pady=6)
            columns=('date','volume','before','peak','last','return')
            self.table=ttk.Treeview(holder,columns=columns,show='headings',height=min(5,len(self.entries)),selectmode='browse')
            style=ttk.Style(self)
            style.configure('Seasonal.Treeview',background=p['BG'],fieldbackground=p['BG'],foreground=p['TEXT'],rowheight=26)
            style.map('Seasonal.Treeview',background=[('selected',p['BLUE'])],foreground=[('selected',p['BG'])])
            self.table.configure(style='Seasonal.Treeview')
            self.table.grid(row=0,column=0,sticky='nsew');holder.columnconfigure(0,weight=1)
            vertical=ttk.Scrollbar(holder,orient='vertical',command=self.table.yview);vertical.grid(row=0,column=1,sticky='ns');self.table.configure(yscrollcommand=vertical.set)
            scroll=ttk.Scrollbar(holder,orient='horizontal',command=self.table.xview);scroll.grid(row=1,column=0,sticky='ew');self.table.configure(xscrollcommand=scroll.set)
            for col in columns:self.table.heading(col,text=t('season_col_'+col));self.table.column(col,width=120 if col in ('date','return') else 85,minwidth=70,stretch=True)
            # Last cycles stay separate per probe/epoch; detail states the identity.
            for i,(_,c,_) in enumerate(self.entries):
                value=lambda key:num(c[key]['value']) if c[key] else '—'
                state=t('season_return_yes') if c['return_state']=='sustained_observed' else t('season_return_no')
                self.table.insert('','end',iid=str(i),values=(stamp(c['session_start']),num(c['volume_ml']),value('baseline'),value('peak'),value('latest'),state))
            self.detail=self.label('',root);self.table.bind('<<TreeviewSelect>>',lambda e:self.selected())
            self.table.selection_set(str(len(self.entries)-1));self.table.see(str(len(self.entries)-1));self.selected()
        self.label(t('season_air_title'),root)
        if r['environment'].get('status') in ('read','fictional'):
            self.label(t('season_air_source').format(source=r['environment'].get('station','—')),root)
        self.graph=tk.Canvas(root,height=145,bg=p['BG'],highlightthickness=0);self.graph.pack(fill='x')
        self.graph.bind('<Configure>',lambda e:vpd_plot(self.graph,r['daily_air'],p));vpd_plot(self.graph,r['daily_air'],p)
        self.label(t('season_air_method'),root)
        if r['schedule'].get('status')=='current_profile_undated':self.label(t('season_lamp_undated'),root)
        elif not r['schedule'].get('history'):self.label(t('season_lamp_missing'),root)
        else:self.label(t('season_lamp_declared'),root)
        self.label(t('season_light_method'),root)
        counts=r['s0']['quality_counts'];audit=r['s0']['quality_audit']
        self.label(t('season_quality').format(rows=counts.get('window_rows',0),issues=len(audit),weather=r['weather_quality'].get('conflicting_instants',0)),root)
        if any(s['epoch'] is None for s in r['s0']['sensors']) or 'historical_assignment_unverified' in r['s0']['warnings']:
            self.label(t('season_identity_unknown'),root)

    def selected(self):
        picked=self.table.selection()
        if not picked:return
        self.detail.configure(text=self.cycle_detail(*self.entries[int(picked[0])]))

    def cycle_detail(self,sensor,c,x):
        air=x['air'];light=x['light']['all_observed_hours']
        peak=c['during_session_peak'];post=c['peak']
        text=t('season_detail').format(sensor=sensor['sensor_name'],during=num(peak['value']) if peak else '—',post=num(post['value']) if post else '—',date=stamp(c['return_since']),temp=num(air['temperature_c']),rh=num(air['humidity_pct']),vpd=num(air['vpd_kpa']),hours=air['occupied_utc_hours'],lux=num(light['lux']),light_hours=light['occupied_utc_hours'])
        return text

    def copy_report(self):
        if self.report is None:return
        lines=[t('season_title'),t('season_asof').format(date=stamp(self.report['s0']['as_of'])),t('season_confidence'),t('season_limits')]
        for sensor,c,x in self.entries:
            lines.append(sensor['sensor_name']+' · '+stamp(c['session_start'])+' · '+num(c['volume_ml'])+' ml')
            lines.append(self.cycle_detail(sensor,c,x))
        lines.extend((t('season_air_method'),t('season_light_method'),t('season_identity_unknown')))
        self.clipboard_clear();self.clipboard_append('\n'.join(lines));self.status.set(t('season_copied'))

def open_panel(parent,plant_id,plant_name,palette,*,db_path,weather_path,schedule_path,demo=False,on_layout=None):
    return Panel(parent,plant_id,plant_name,palette,db_path=db_path,weather_path=weather_path,schedule_path=schedule_path,demo=demo,on_layout=on_layout)
