"""Local dated photo journal; no network or automatic import."""
import os,tkinter as tk
from tkinter import ttk,filedialog,messagebox
from i18n import traduire_courant as t


def open_window(parent,plant_id,palette,*,host=None,on_close=None):
    from ui_scroll_form import create
    from meteo_nappes import harmoniser
    import plant_photos as store
    window=host if host is not None else tk.Toplevel(parent)
    window.title(t('photo_title'));window.configure(bg=palette['BG'])
    if host is None:window.geometry('850x680');window.minsize(520,400)
    body,footer=create(window,palette)
    tk.Label(body,text=t('photo_note'),wraplength=700,justify='left').pack(fill='x',padx=16,pady=8)
    demo=os.environ.get('BOTANEO_DEMO')=='1';state={'rows':[],'image':None,'busy':False}
    status=tk.StringVar()
    table=ttk.Treeview(body,columns=('date','caption'),show='headings',height=5,selectmode='browse')
    table.heading('date',text=t('nav_event_date'));table.heading('caption',text=t('photo_caption'))
    table.column('date',width=130,stretch=False);table.column('caption',width=460)
    table.pack(fill='x',padx=16,pady=6)
    preview=tk.Label(body);preview.pack(fill='both',expand=True,padx=16,pady=6)
    tk.Label(footer,textvariable=status,justify='left',wraplength=700).pack(fill='x')
    actions=tk.Frame(footer);actions.pack(fill='x')
    def chosen():
        rows=table.selection()
        return state['rows'][int(rows[0])] if rows else None
    def show(event=None):
        record=chosen()
        if not record:return
        try:
            from PIL import Image,ImageTk,ImageDraw
            if demo:
                image=Image.new('RGB',(700,420),'#DCEADB');ImageDraw.Draw(image).text((30,30),'DEMO - '+record['observed_date'],fill='#223228')
            else:
                image=Image.open(store.image_path(record));image.load()
            image.thumbnail((max(240,min(800,window.winfo_width()-70)),420))
            state['image']=ImageTk.PhotoImage(image,master=window)
            preview.configure(image=state['image'],text='')
            edit_button.configure(state='disabled' if demo else 'normal')
        except Exception:
            state['image']=None;preview.configure(image='',text=t('photo_image_missing'))
    def refresh(select=None):
        previous=chosen();table.delete(*table.get_children())
        try:
            rows=([{'id':str(i),'observed_date':day,'caption':t('photo_demo')} for i,day in enumerate(('2026-10-20','2026-10-10','2026-10-01'))] if demo else store.list_photos(plant_id))
        except Exception:status.set(t('photo_failed'));return
        state['rows']=rows
        for index,row in enumerate(rows):table.insert('','end',iid=str(index),values=(row['observed_date'] or t('photo_date_unknown'),row['caption']))
        total=sum(row.get('bytes',0) for row in rows)
        status.set(t('photo_count').format(count=len(rows),size=f'{total/1024/1024:.1f}'))
        edit_button.configure(state='disabled')
        if rows:
            target=select or (previous or {}).get('id')
            index=next((i for i,row in enumerate(rows) if row['id']==target),0)
            table.selection_set(str(index));show()
        else:preview.configure(image='',text=t('photo_empty'));state['image']=None
    def edit_dialog(record=None,path=None,proposed='',next_file=None):
        dialog=tk.Toplevel(window);dialog.title(t('photo_edit') if record else t('photo_import'));dialog.transient(window)
        dialog.geometry('560x540');dialog.minsize(420,320)
        form,buttons=create(dialog,palette)
        if path:
            from pathlib import Path
            tk.Label(form,text=Path(path).name,wraplength=480).pack(fill='x',padx=16,pady=4)
            try:
                from PIL import Image,ImageTk,ImageOps
                with Image.open(path) as image:
                    image.thumbnail((360,180));image=ImageOps.exif_transpose(image)
                    dialog._photo_preview=ImageTk.PhotoImage(image,master=dialog)
                tk.Label(form,image=dialog._photo_preview).pack(pady=4)
            except Exception:pass
        tk.Label(form,text=t('photo_date_note'),wraplength=480,justify='left').pack(fill='x',padx=16,pady=8)
        stamp=tk.StringVar(value=(record or {}).get('observed_date') or proposed)
        tk.Label(form,text=t('photo_date_label')).pack(anchor='w',padx=16)
        ttk.Entry(form,textvariable=stamp).pack(fill='x',padx=16,pady=4)
        caption=tk.StringVar(value=(record or {}).get('caption',''))
        tk.Label(form,text=t('photo_caption')).pack(anchor='w',padx=16)
        ttk.Entry(form,textvariable=caption).pack(fill='x',padx=16,pady=4)
        feedback=tk.StringVar();tk.Label(form,textvariable=feedback,wraplength=480,justify='left').pack(fill='x',padx=16,pady=8)
        initial=(stamp.get(),caption.get())
        def close():
            if (stamp.get(),caption.get())!=initial and not messagebox.askyesno(t('photo_title'),t('photo_discard_draft'),parent=dialog):return
            dialog.destroy()
        dialog.protocol('WM_DELETE_WINDOW',close)
        def save():
            try:store._date(stamp.get().strip())
            except (ValueError,TypeError):feedback.set(t('photo_date_invalid'));return
            if len(caption.get())>2000:feedback.set(t('photo_failed'));return
            if record:
                try:store.edit_photo(plant_id,record['id'],observed_date=stamp.get().strip(),caption=caption.get())
                except Exception:feedback.set(t('photo_failed'));return
                dialog.destroy();refresh(record['id']);return
            # Explicit confirmation authorizes this one file only. Closing stops the batch.
            observed=stamp.get().strip();note=caption.get();dialog.destroy()
            state['busy']=True;add_button.configure(state='disabled');status.set(t('photo_importing'))
            import threading,queue
            pending=queue.Queue()
            def worker():
                try:pending.put({'ok':True,**store.import_photo(plant_id,path,observed_date=observed,caption=note,date_basis='exif_confirmed' if proposed and observed==proposed else 'user')})
                except Exception:pending.put({'ok':False})
            def finished(result):
                state['busy']=False;add_button.configure(state='normal');refresh(result.get('id'))
                status.set(t('photo_duplicate') if result.get('duplicate') else t('photo_saved') if result['ok'] else t('photo_failed'))
                if result['ok'] and next_file:next_file()
            threading.Thread(target=worker,daemon=True).start()
            from ui_async_result import deliver
            deliver(window,pending,finished)
        ttk.Button(buttons,text=t('save') if record else t('photo_import_confirm'),command=save).pack(side='right',padx=6,pady=6)
        ttk.Button(buttons,text=t('cancel'),command=close).pack(side='right',padx=6,pady=6)
        harmoniser(dialog,palette)
    def add():
        if state['busy']:return
        if demo:status.set(t('photo_demo'));return
        paths=list(filedialog.askopenfilenames(parent=window,title=t('photo_import'),filetypes=[('JPEG / PNG / WebP','*.jpg *.jpeg *.png *.webp')]))
        def next_file():
            if not paths:return
            path=paths.pop(0)
            try:info=store.inspect_photo(path)
            except Exception:status.set(t('photo_failed'));return
            edit_dialog(path=path,proposed=info['date'],next_file=next_file)
        next_file()
    add_button=tk.Button(actions,text=t('photo_import'),command=add);add_button.pack(side='left',padx=4,pady=4)
    edit_button=tk.Button(actions,text=t('photo_edit'),command=lambda:edit_dialog(record=chosen()),state='disabled');edit_button.pack(side='left',padx=4,pady=4)
    tk.Button(actions,text=t('lighting_close'),command=on_close or window.destroy).pack(side='left',padx=4,pady=4)
    from ui_action_flow import reflow_actions
    reflow_actions(actions)
    table.bind('<<TreeviewSelect>>',show)
    harmoniser(window,palette);refresh()
    return window
