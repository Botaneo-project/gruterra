"""Guided, explicit discovery. No collection on opening; no automatic association."""
import tkinter as tk
from tkinter import ttk
import asyncio,threading,queue,os
import time,math
import support_diagnostic
from sensor_discovery import BLE_SCAN_SECONDS
from i18n import traduire_courant as t


def open_window(parent,palette,*,on_bluetooth,busy=lambda:False):
    from meteo_nappes import harmoniser
    window=tk.Toplevel(parent);window.title(t('add_sensor_title'));window.geometry('700x530');window.minsize(530,420)
    from ui_scroll_form import create
    body,footer=create(window,palette)
    def label(key):
        w=tk.Label(body,text=t(key),justify='left',anchor='w',wraplength=600);w.pack(fill='x',padx=16,pady=6)
        w.bind('<Configure>',lambda e:w.configure(wraplength=max(160,e.width-16)))
    label('setup_ble_note')
    def open_inventory():
        from sensor_inventory_ui import open_window
        open_window(window, palette)
    from i18n import langue_courante
    tk.Button(body, text='Sensor inventory' if langue_courante() == 'en' else 'Inventaire des capteurs',
              command=open_inventory).pack(anchor='w', padx=16, pady=4)
    status=tk.StringVar();results=[];mailbox=queue.Queue();running=False;deadline=0
    table=ttk.Treeview(body,columns=('name','address','status'),show='headings',height=5,selectmode='browse')
    for key,title in zip(('name','address','status'),('sensor_name','bluetooth_address','setup_compatibility')):
        table.heading(key,text=t(title));table.column(key,width=175,minwidth=100)
    table.pack(fill='x',padx=16,pady=6)
    def scan():
        nonlocal running,deadline
        if running:return
        if busy():status.set(t('wait_sync_before_sensor'));return
        import database
        occupied=[row[2] for row in database.get_capteurs() if row[8]] if os.environ.get('BOTANEO_DEMO')!='1' else []
        support_diagnostic.emit("scan_start", "bluetooth")
        running=True;deadline=time.monotonic()+BLE_SCAN_SECONDS
        scan_button.configure(state='disabled');choose_button.configure(state='disabled')
        status.set(t('setup_scan_countdown').format(seconds=BLE_SCAN_SECONDS))
        def worker():
            try:
                from sensor_discovery import discover_ble
                mailbox.put(asyncio.run(discover_ble(occupied)))
            except Exception as error:
                support_diagnostic.exception(type(error), error.__traceback__, "bluetooth")
                support_diagnostic.emit("scan_failed", "bluetooth")
                mailbox.put(None)
        threading.Thread(target=worker,daemon=True).start();window.after(100,poll)
    def poll():
        nonlocal running
        if not window.winfo_exists():return
        try:rows=mailbox.get_nowait()
        except queue.Empty:
            seconds=max(0,math.ceil(deadline-time.monotonic()))
            status.set(t('setup_scan_countdown').format(seconds=seconds) if seconds else t('setup_scan_finishing'))
            window.after(100,poll);return
        running=False;scan_button.configure(state='normal');choose_button.configure(state='normal');results.clear();table.delete(*table.get_children())
        if rows is None:status.set(t('setup_scan_failed'));return
        support_diagnostic.emit("scan_done", "bluetooth", count=len(rows), duration_ms=max(0, int((time.monotonic()-deadline+BLE_SCAN_SECONDS)*1000)))
        results.extend(rows)
        for index,row in enumerate(rows):
            key='setup_already' if row['occupied'] else 'setup_supported' if row['supported'] else 'setup_unknown'
            table.insert('','end',iid=str(index),values=(row['name'],row['address'],t(key)))
        status.set(t('setup_scan_done').format(count=len(rows)))
    scan_button=tk.Button(body,text=t('setup_scan_pc'),command=scan);scan_button.pack(anchor='w',padx=16,pady=6)
    def pending_sensors():
        if running:return
        import database
        rows=[(999,'Flower care · Démo','AA:BB:CC:00:00:99',None,None,None,None,None,1)] if os.environ.get('BOTANEO_DEMO')=='1' else database.get_capteurs()
        results.clear();table.delete(*table.get_children())
        for row in rows:
            if row[8] and row[3] is None:
                item={'address':row[2],'name':row[1],'registered_id':row[0],'supported':True,'occupied':False}
                index=len(results);results.append(item)
                table.insert('','end',iid=str(index),values=(row[1],row[2],t('sensor_unassigned_choice')))
        status.set(t('setup_scan_done').format(count=len(results)))
    tk.Button(body,text=t('sensor_pending_open'),command=pending_sensors).pack(anchor='w',padx=16,pady=4)
    def archived_tests():
        if running:return
        import database
        from sensor_test_ui import archive_path
        results.clear();table.delete(*table.get_children())
        demo=os.environ.get('BOTANEO_DEMO')=='1'
        rows=[(999,'Flower care · Démo','AA:BB:CC:00:00:99',1,None,None,None,None,1)] if demo else database.get_capteurs()
        for row in rows:
            if not row[8] or row[3] is None or not row[2] or not archive_path(row[2],demo).is_file():continue
            index=len(results)
            results.append({'address':row[2],'name':row[1],'registered_id':row[0],'supported':False,'occupied':True,'test_archived':True})
            table.insert('','end',iid=str(index),values=(row[1],row[2],t('sensor_test_archived')))
        status.set(t('setup_scan_done').format(count=len(results)))
    tk.Button(body,text=t('sensor_test_archives'),command=archived_tests).pack(anchor='w',padx=16,pady=4)

    def open_sensor_test():
        selected=table.selection()
        if not selected:
            status.set(t('sensor_test_select'));return
        row=results[int(selected[0])]
        if os.environ.get('BOTANEO_DEMO')!='1' and not row.get('registered_id'):
            status.set(t('sensor_test_select'));return
        try:
            from sensor_test_ui import open_window as open_test
            open_test(window,palette,row['address'],row['name'],demo_archived=bool(row.get('test_archived')))
        except Exception:
            status.set(t('sensor_test_failed'))
    tk.Button(body,text=t('sensor_test_open'),command=open_sensor_test).pack(anchor='w',padx=16,pady=4)

    def choose():
        selected=table.selection()
        if not selected:return
        row=results[int(selected[0])]
        if row['occupied'] or not row['supported']:status.set(t('setup_choose_supported'));return
        if os.environ.get('BOTANEO_DEMO')=='1':status.set(t('setup_demo'));return
        if busy():status.set(t('wait_sync_before_sensor'));return
        if on_bluetooth(row) is not False:
            window.destroy()
    choose_button=tk.Button(body,text=t('setup_use'),command=choose)
    choose_button.pack(anchor='w',padx=16,pady=4)
    def manual():
        if os.environ.get('BOTANEO_DEMO')=='1':status.set(t('setup_demo'));return
        if busy():status.set(t('wait_sync_before_sensor'));return
        if on_bluetooth() is not False:
            window.destroy()
    tk.Button(body,text=t('setup_manual'),command=manual).pack(anchor='w',padx=16,pady=4)
    label('setup_ha_note')
    def ha():
        from home_assistant_ui import open_window
        open_window(window,palette)
    tk.Button(body,text=t('setup_ha_open'),command=ha).pack(anchor='w',padx=16,pady=6)
    tk.Label(footer,textvariable=status,justify='left',wraplength=580).pack(fill='x')
    tk.Button(footer,text=t('ha_close'),command=window.destroy).pack(anchor='e')
    harmoniser(window,palette)
    return window
