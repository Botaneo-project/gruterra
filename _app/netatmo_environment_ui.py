"""Embedded, optional environmental summaries from the local XLSX export."""
import sqlite3
import tkinter as tk
from tkinter import ttk
from datetime import date, timedelta
from botaneo_config import DATA_DIR, DEMO_MODE
from i18n import traduire_courant as t
import netatmo_plant_environment as env


def vpd_graph_points(values, width, height):
    """Map available daily averages onto dates without filling missing days."""
    points = sorted((date.fromisoformat(v['day']), float(v['vpd']), int(v['count']))
                    for v in values if v.get('vpd') is not None and v.get('count', 0) > 0)
    if not points:
        return [], 1.0
    left, right, top, bottom = 55, max(95, width-20), 18, max(55, height-34)
    first, last = points[0][0], points[-1][0]
    span = max(1, (last-first).days)
    maximum = max(0.1, max(p[1] for p in points) * 1.15)
    return [(day, val, count, left + (day-first).days/span*(right-left),
             bottom-val/maximum*(bottom-top)) for day,val,count in points], maximum


def draw_vpd_graph(canvas, values, palette):
    canvas.delete('all')
    width, height = max(canvas.winfo_width(), 180), max(canvas.winfo_height(), 100)
    points, maximum = vpd_graph_points(values, width, height)
    if not points:
        return
    left, right, top, bottom = 55, max(95, width-20), 18, max(55, height-34)
    for index in range(3):
        y = bottom-index*(bottom-top)/2
        canvas.create_line(left,y,right,y,fill=palette['BORDER'])
        canvas.create_text(left-6,y,text=f'{maximum*index/2:.2f}',anchor='e',fill=palette['SECONDARY'])
    canvas.create_text(4,4,text='kPa',anchor='nw',fill=palette['TEXT'])
    canvas.create_text(left,bottom+8,text=points[0][0].strftime('%d/%m'),anchor='nw',fill=palette['SECONDARY'])
    if len(points)>1:
        canvas.create_text(right,bottom+8,text=points[-1][0].strftime('%d/%m'),anchor='ne',fill=palette['SECONDARY'])
    previous = None
    for day,value,count,x,y in points:
        if previous and (day-previous[0]).days == 1:
            canvas.create_line(previous[3],previous[4],x,y,fill=palette['BLUE'],width=2)
        canvas.create_oval(x-3,y-3,x+3,y+3,fill=palette['BLUE'],outline=palette['BLUE'])
        previous=(day,value,count,x,y)


def comparison_lines(item):
    """Display observed values and coverage, never an automatic causal claim."""
    start=item['start'].strftime('%d/%m/%Y %H:%M')
    end=item['end'].strftime('%H:%M')
    volume=(f"{item['volume']:g} ml" if item['volume'] is not None else t('environment_cycle_volume_unknown'))
    lines=[t('environment_cycle_heading').format(start=start,end=end,volume=volume,count=item['apports'])]
    if item['sensor']:
        def observation(value):
            return (f"{value[1]:g} % ({value[0].strftime('%d/%m %H:%M')})" if value else t('environment_cycle_missing'))
        lines.append(t('environment_cycle_soil').format(sensor=item['sensor'],before=observation(item['initial']),after=observation(item['last'])))
    else:
        lines.append(t('environment_cycle_sensor_unknown'))
    for label,key in ((t('environment_cycle_before'),'before'),(t('environment_cycle_after'),'after')):
        result=item[key]
        start_day=item[key+'_start'];end_day=item[key+'_end']
        dates=(start_day.strftime('%d/%m')+'–'+(end_day-timedelta(days=1)).strftime('%d/%m') if end_day>start_day else '—')
        coverage=t('environment_cycle_coverage').format(days=result['days'],expected=result['expected_days'],pairs=result['pairs'])
        if result['temperature'] is None:
            lines.append(t('environment_cycle_not_enough').format(label=label,dates=dates,coverage=coverage))
        else:
            lines.append(t('environment_cycle_weather').format(label=label,dates=dates,coverage=coverage,
                temp=f"{result['temperature']:.1f}",humidity=f"{result['humidity']:.1f}",vpd=f"{result['vpd']:.2f}"))
    return lines


def _wrapped_label(parent,text,palette):
    label=tk.Label(parent,text=text,bg=palette['BG'],fg=palette['TEXT'],
                   anchor='w',justify='left',wraplength=700)
    label.pack(fill='x',pady=2)
    label.bind('<Configure>',lambda event:label.configure(wraplength=max(100,event.width-12)))
    return label


def open_panel(parent, plant_id, plant_name, palette):
    path=DATA_DIR/'netatmo_interieur_export.sqlite3'
    notice=tk.StringVar(master=parent)
    demo_link=[False]
    _wrapped_label(parent,t('environment_explain'),palette)
    box=ttk.Combobox(parent,state='readonly',width=25);box.pack(fill='x',pady=4)
    try:
        from meteo_nappes import harmoniser
        harmoniser(box,palette)
    except (KeyError,tk.TclError):
        pass
    row=tk.Frame(parent,bg=palette['BG']);row.pack(fill='x',pady=4)
    action=tk.Button(row,text=t('environment_link'),bg=palette['BG'],fg=palette['TEXT'])
    action.pack(side='left',padx=6)
    remove=tk.Button(row,text=t('environment_unlink'),bg=palette['BG'],fg=palette['TEXT'])
    remove.pack(side='left')
    tk.Label(parent,textvariable=notice,bg=palette['BG'],fg=palette['TEXT'],anchor='w',
             justify='left',wraplength=700).pack(fill='x',pady=4)
    period_row=tk.Frame(parent,bg=palette['BG']);period_row.pack(fill='x',pady=4)
    tk.Label(period_row,text=t('environment_period'),bg=palette['BG'],fg=palette['TEXT']).pack(side='left')
    period=ttk.Combobox(period_row,state='readonly',values=[t('environment_14_days'),t('environment_30_days'),t('environment_90_days'),t('environment_365_days')],width=20)
    period.current(0);period.pack(side='left',padx=8)
    try:
        harmoniser(period,palette)
    except (NameError,KeyError,tk.TclError):
        pass
    results=tk.Frame(parent,bg=palette['BG']);results.pack(fill='x')
    source_list=[]

    def refresh():
        nonlocal source_list
        for child in results.winfo_children():child.destroy()
        try:
            source_list=[('Demo','Station démo')] if DEMO_MODE else env.stations(path)
            selected=(('Demo','Station démo') if demo_link[0] else None) if DEMO_MODE else env.linked(path,plant_id,plant_name)
            box.configure(values=[home+' · '+station for home,station in source_list])
            if selected in source_list:box.current(source_list.index(selected))
            elif source_list:box.current(0)
            action.configure(state='normal' if source_list else 'disabled')
            remove.configure(state='normal' if selected else 'disabled')
            if not source_list:
                notice.set(t('environment_empty'));return
            if not selected:
                notice.set(t('environment_choose'));return
            notice.set(t('environment_attached').format(station=selected[1]))
            comparisons_box=tk.Frame(results,bg=palette['BG']);comparisons_box.pack(fill='x',pady=5)
            def compare_cycles():
                for child in comparisons_box.winfo_children():child.destroy()
                try:
                    if DEMO_MODE:
                        from datetime import date,datetime
                        w={'days':7,'expected_days':7,'pairs':336,'temperature':22.,'humidity':60.,'vpd':1.06}
                        cycles=[{'start':datetime(2026,10,20,22,7),'end':datetime(2026,10,20,22,18),
                          'volume':70,'apports':2,'sensor':'Demo','initial':(datetime(2026,10,20,21),16),
                          'last':(datetime(2026,10,27,21),18),'before':w,'after':w,
                          'before_start':date(2026,10,13),'before_end':date(2026,10,20),
                          'after_start':date(2026,10,21),'after_end':date(2026,10,28)}]
                    else:
                        from database import DB_PATH
                        from environment_cycle_analysis import comparisons
                        cycles=comparisons(DB_PATH,path,plant_id,*selected)
                    _wrapped_label(comparisons_box,t('environment_cycle_method'),palette)
                    if not cycles:
                        tk.Label(comparisons_box,text=t('environment_cycle_none'),bg=palette['BG'],fg=palette['TEXT']).pack(anchor='w')
                    for cycle in cycles:
                        for line in comparison_lines(cycle):
                            _wrapped_label(comparisons_box,line,palette)
                except (sqlite3.Error,OSError,ValueError,KeyError,TypeError,ImportError):
                    tk.Label(comparisons_box,text=t('environment_unavailable'),bg=palette['BG'],fg=palette['TEXT']).pack(anchor='w')
            tk.Button(results,text=t('environment_cycle_button'),command=compare_cycles,bg=palette['BG'],fg=palette['TEXT']).pack(anchor='w',before=comparisons_box)
            values=([{'day':'2026-10-20','count':48,'temperature':22.,'humidity':60.,'vpd':1.06},
                     {'day':'2026-10-21','count':46,'temperature':21.,'humidity':62.,'vpd':0.94}]
                    if DEMO_MODE else env.daily(path,*selected,limit=(14,30,90,365)[max(0,period.current())]))
            if not values:
                tk.Label(results,text=t('environment_no_values'),bg=palette['BG'],fg=palette['TEXT']).pack(anchor='w');return
            _wrapped_label(results,t('environment_vpd_chart_title'),palette)
            _wrapped_label(results,t('environment_vpd_chart_help'),palette)
            chart=tk.Canvas(results,height=170,bg=palette['BG'],highlightthickness=0)
            chart.pack(fill='x',pady=(0,6))
            chart.bind('<Configure>',lambda event:draw_vpd_graph(chart,values,palette))
            for value in values:
                text=t('environment_day').format(day=value['day'],count=value['count'],
                    temperature=f"{value['temperature']:.1f}",humidity=f"{value['humidity']:.1f}",vpd=f"{value['vpd']:.2f}")
                tk.Label(results,text=text,bg=palette['BG'],fg=palette['TEXT'],anchor='w',justify='left',wraplength=700).pack(fill='x',pady=1)
        except (sqlite3.Error,OSError,ValueError,KeyError):
            action.configure(state='disabled');remove.configure(state='disabled');notice.set(t('environment_unavailable'))

    def associate():
        index=box.current()
        if index<0 or index>=len(source_list):return
        try:
            if DEMO_MODE:demo_link[0]=True
            else:env.link(path,plant_id,plant_name,*source_list[index])
            refresh()
        except (sqlite3.Error,OSError,ValueError):
            notice.set(t('environment_save_failed'))
    action.configure(command=associate)
    def disassociate():
        try:
            if DEMO_MODE:demo_link[0]=False
            else:env.unlink(path,plant_id,plant_name)
            refresh()
        except (sqlite3.Error,OSError,ValueError):
            notice.set(t('environment_save_failed'))
    remove.configure(command=disassociate)
    period.bind('<<ComboboxSelected>>',lambda event:refresh())
    refresh()
