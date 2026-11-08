"""Backup status and safe temporary archive check."""
import threading,tempfile
import tkinter as tk
from tkinter import filedialog,simpledialog
from pathlib import Path
from raspberry_backup_status import read_status

def open_window(parent,*,palette,t,demo=False):
    w=tk.Toplevel(parent);w.title(t('backup_status_title'));w.configure(bg=palette['card']);w.geometry('740x520');w.minsize(430,350);w.transient(parent)
    tk.Label(w,text=t('backup_status_title'),font=('Segoe UI',16,'bold'),bg=palette['card'],fg=palette['text']).pack(anchor='w',padx=16,pady=(14,4))
    tk.Label(w,text=t('backup_status_explain'),bg=palette['card'],fg=palette['secondary'],wraplength=690,justify='left').pack(anchor='w',padx=16,pady=(0,8))
    bar=tk.Frame(w,bg=palette['card']);bar.pack(side='bottom',fill='x',padx=16,pady=10)
    box=tk.Text(w,wrap='word',height=12,bg=palette['bg'],fg=palette['text'],font=('Segoe UI',10),relief='flat');box.pack(fill='both',expand=True,padx=16,pady=5);box.configure(state='disabled')
    status=tk.StringVar(value=t('backup_status_wait'))
    tk.Label(w,textvariable=status,bg=palette['card'],fg=palette['secondary'],wraplength=690,justify='left').pack(fill='x',padx=16,pady=5)
    def render(result):
        if not result.get('ok'):
            text=t('backup_status_unavailable')
        else:
            lines=[t('backup_status_demo') if result.get('demo') else t('backup_status_last')]
            for key,row in result['items'].items():
                lines.append('\n'+t('backup_status_'+key)+' : '+t('backup_state_'+row['state'])+((' · '+row['time']) if row['time'] else '')+(' · '+t('backup_schedule_'+row.get('schedule','unknown')) if row.get('schedule') not in (None,'not_applicable') else ''))
            lines.append('\n\n'+t('backup_status_limits'))
            text=''.join(lines)
        box.configure(state='normal');box.delete('1.0','end');box.insert('1.0',text);box.configure(state='disabled');status.set(t('backup_status_ready'))
    def deliver(callback,result):
        try:
            if w.winfo_exists():w.after(0,lambda:callback(result) if w.winfo_exists() else None)
        except RuntimeError:pass
    def refresh():
        status.set(t('backup_status_wait'));threading.Thread(target=lambda:deliver(render,read_status(demo=demo)),daemon=True).start()
    def verify():
        if demo:status.set(t('backup_status_demo_verify'));return
        path=filedialog.askopenfilename(parent=w,title=t('backup_verify_choose'),filetypes=[('Gruterra','*.gtrbackup'),('All','*')])
        if not path:return
        phrase=simpledialog.askstring(t('backup_verify_title'),t('backup_verify_phrase'),show='•',parent=w)
        if not phrase:return
        status.set(t('backup_verify_running'))
        def worker():
            try:
                from archive_secure import verify_and_restore
                with Path(path).open('rb') as f:blob=f.read(20*1024*1024+101)
                with tempfile.TemporaryDirectory(prefix='gruterra-archive-check-') as tmp:result=verify_and_restore(blob,phrase,tmp)
                message=t('backup_verify_ok').format(count=len(result['files']))
            except Exception:message=t('backup_verify_failed')
            deliver(status.set,message)
        threading.Thread(target=worker,daemon=True).start()
    def button(text,command):return tk.Button(bar,text=text,command=command,bg=palette['button_bg'],fg=palette['button_fg'],activebackground=palette['button_bg'],activeforeground=palette['button_fg'],relief='flat',padx=9,pady=5)
    button(t('backup_status_refresh'),refresh).pack(side='left',padx=(0,6))
    button(t('backup_verify_title'),verify).pack(side='left')
    button(t('close'),w.destroy).pack(side='right')
    refresh();return w
