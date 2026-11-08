"""Explicit preview and local export. No upload and no application/database imports."""
from pathlib import Path
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import json
import os
import threading
import queue
import support_diagnostic as diagnostic

TEXT = {
 'fr': {
  'title': 'Diagnostic Gruterra', 'intro': 'Créer un diagnostic à transmettre au support',
  'note': 'Événements techniques autorisés des 7 derniers jours ; diagnostic Raspberry facultatif.\nExclut les bases, photos, paramètres privés et anciens journaux.\nAucun envoi automatique. Ce fichier ne remplace pas une sauvegarde.',
  'empty': 'Aucun événement disponible. Relancez Gruterra puis reproduisez le problème si possible.',
  'save': 'Créer le ZIP…', 'close': 'Fermer', 'done': 'Diagnostic créé. Vous pouvez le transmettre vous-même au support.',
  'fail': 'Le diagnostic n’a pas pu être créé. Choisissez un nouveau fichier dans un dossier accessible.',
  'summary': 'Période : 7 derniers jours\nÉvénements disponibles : {count}\nVersion Gruterra : {version}',
  'pi_add': 'Ajouter le diagnostic Raspberry', 'pi_wait': 'Lecture du Raspberry…', 'pi_ok': 'Diagnostic Raspberry ajouté à l’aperçu.', 'pi_fail': 'Raspberry indisponible ou non configuré. Le diagnostic PC reste disponible.',
  'details': '▸ Détails techniques', 'hide_details': '▾ Masquer les détails techniques',
 },
 'en': {
  'title': 'Gruterra diagnostics', 'intro': 'Create a diagnostic report for support',
  'note': 'Includes permitted technical events from the last 7 days; Raspberry diagnostics are optional.\nExcludes databases, photos, private settings and older log formats.\nNothing is uploaded. This file is not a backup.',
  'empty': 'No events available. Restart Gruterra and reproduce the problem if possible.',
  'save': 'Create ZIP…', 'close': 'Close', 'done': 'Diagnostic created. You can send it to support yourself.',
  'fail': 'Could not create the diagnostic. Choose a new file in a writable folder.',
  'summary': 'Period: last 7 days\nAvailable events: {count}\nGruterra version: {version}',
  'pi_add': 'Add Raspberry diagnostics', 'pi_wait': 'Reading Raspberry…', 'pi_ok': 'Raspberry diagnostics added to the preview.', 'pi_fail': 'Raspberry unavailable or not configured. PC diagnostics remain available.',
  'details': '▸ Technical details', 'hide_details': '▾ Hide technical details',
 }}


def open_window(parent, root, *, demo=False, language='fr', palette=None):
    words = TEXT['en' if language == 'en' else 'fr']
    colors = palette or {'BG': '#f2f6f1', 'TEXT': '#223228', 'CARD': '#fbfdf9'}
    bg, fg, card = colors['BG'], colors['TEXT'], colors.get('CARD', colors['BG'])
    win = tk.Toplevel(parent)
    win.title(words['title']); win.geometry('760x480'); win.minsize(500, 420); win.configure(bg=bg)
    tk.Label(win, text=words['intro'], bg=bg, fg=fg, font=('Segoe UI', 13, 'bold'), anchor='w').pack(fill='x', padx=16, pady=(14, 6))
    note = tk.Label(win, text=words['note'], bg=bg, fg=fg, justify='left', anchor='w', wraplength=710)
    note.pack(fill='x', padx=16, pady=6)
    note.bind('<Configure>', lambda e: note.configure(wraplength=max(200, e.width-8)) if note.cget('wraplength') != max(200, e.width-8) else None)
    bundle = diagnostic.snapshot(root, demo=demo)
    manifest = bundle['manifest']
    summary = words['summary'].format(count=manifest['events'], version=manifest['application_version'])
    if not manifest['events']: summary += '\n'+words['empty']
    summary_label=tk.Label(win,text=summary,bg=bg,fg=fg,anchor='w',justify='left',wraplength=710)
    summary_label.pack(fill='x',padx=16,pady=6)
    summary_width=[None]
    def wrap_summary(event):
        width=max(200,event.width-8)
        if summary_width[0]!=width:summary_width[0]=width;summary_label.configure(wraplength=width)
    summary_label.bind('<Configure>',wrap_summary)
    footer = tk.Frame(win, bg=bg); footer.pack(side='bottom', fill='x', padx=16, pady=12)
    frame = tk.Frame(win, bg=bg)
    expanded=[False]
    def toggle_details():
        expanded[0]=not expanded[0]
        if expanded[0]:frame.pack(fill='both',expand=True,padx=16)
        else:frame.pack_forget()
        details_button.configure(text=words['hide_details'] if expanded[0] else words['details'])
    details_button=tk.Button(win,text=words['details'],command=toggle_details,bg=bg,fg=fg,relief='flat',anchor='w')
    details_button.pack(fill='x',padx=16,pady=4)
    view = tk.Text(frame, bg=card, fg=fg, wrap='word', relief='flat', height=12, insertbackground=fg)
    scroll = ttk.Scrollbar(frame, command=view.yview); scroll.pack(side='right', fill='y')
    view.configure(yscrollcommand=scroll.set); view.pack(fill='both', expand=True)
    view.insert('1.0', json.dumps(bundle, ensure_ascii=False, indent=2)); view.configure(state='disabled')
    def save():
        name = filedialog.asksaveasfilename(parent=win, title=words['save'], initialfile=diagnostic.dated_name(), confirmoverwrite=False, defaultextension='.zip', filetypes=[('ZIP', '*.zip')])
        if not name: return
        try:
            # Export the exact preview, not a later snapshot containing unseen events.
            created = diagnostic.export_new_bundle(bundle, name)
        except Exception:
            messagebox.showerror(words['title'], words['fail'], parent=win)
            return
        messagebox.showinfo(words['title'], words['done'] + '\n\n' + created.name, parent=win)
    def add_pi():
        pi_button.configure(state='disabled', text=words['pi_wait'])
        save_button.configure(state='disabled')
        results=queue.Queue(maxsize=1)
        def worker():
            try:
                from suivi_raspberry import load_config
                import raspberry_support
                config_dir=Path(os.environ.get('BOTANEO_CONFIG_DIR',str(Path(root)/'_config')))
                data=raspberry_support.collect(load_config(config_dir/'raspberry.local.json'))
            except Exception:
                data=None
            results.put(data)
        def complete():
            try: data=results.get_nowait()
            except queue.Empty:
                if win.winfo_exists(): win.after(100,complete)
                return
            if not win.winfo_exists(): return
            pi_button.configure(state='normal',text=words['pi_add'])
            save_button.configure(state='normal')
            if data is None:
                messagebox.showinfo(words['title'],words['pi_fail'],parent=win);return
            bundle['raspberry']=data
            bundle['manifest']['files']=['manifest.json','events.jsonl','raspberry.json']
            view.configure(state='normal');view.delete('1.0','end');view.insert('1.0',json.dumps(bundle,ensure_ascii=False,indent=2));view.configure(state='disabled')
            summary_label.configure(text=summary+'\n'+words['pi_ok'])
        threading.Thread(target=worker,daemon=True).start()
        win.after(100,complete)
    save_button=tk.Button(footer, text=words['save'], command=save, bg=card, fg=fg, padx=12, pady=6)
    save_button.pack(side='left')
    if not demo:
        pi_button=tk.Button(footer,text=words['pi_add'],command=add_pi,bg=card,fg=fg,padx=12,pady=6)
        pi_button.pack(side='left',padx=6)
    tk.Button(footer, text=words['close'], command=win.destroy, bg=card, fg=fg, padx=12, pady=6).pack(side='right')
    return win
