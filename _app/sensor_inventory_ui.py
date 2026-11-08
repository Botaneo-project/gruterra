"""Inventaire en lecture seule ; aucune découverte ni commande matérielle."""
import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import json
import os
from pathlib import Path
from i18n import langue_courante
from sensor_inventory import read_inventory, filter_inventory, snapshot, compare_snapshot


def open_window(parent, palette):
    import database
    from meteo_nappes import harmoniser
    en = langue_courante() == 'en'
    def tr(fr, english):
        return english if en else fr
    window = tk.Toplevel(parent)
    window.title(tr('Inventaire des capteurs', 'Sensor inventory'))
    window.geometry('850x460')
    window.minsize(420, 300)
    top = tk.Frame(window)
    top.pack(fill='x', padx=12, pady=8)
    tk.Label(top, text=tr('Rechercher', 'Search')).pack(side='left')
    query = tk.StringVar()
    tk.Entry(top, textvariable=query).pack(side='left', fill='x', expand=True, padx=8)
    choices = [('all', tr('Tous', 'All')), ('active', tr('Actifs', 'Active')),
               ('unassigned', tr('Sans plante', 'Unassigned')),
               ('retired', tr('Anciens', 'Retired')),
               ('duplicates', tr('Adresses actives en double', 'Duplicate active addresses'))]
    selected = tk.StringVar(value=choices[0][1])
    select = ttk.Combobox(top, textvariable=selected, values=[x[1] for x in choices], state='readonly', width=20)
    select.pack(side='right')
    frame = tk.Frame(window)
    frame.pack(fill='both', expand=True, padx=12)
    columns = ('id', 'name', 'address', 'plant', 'status', 'last', 'firmware')
    table = ttk.Treeview(frame, columns=columns, show='headings')
    for column, title, width in zip(columns,
            [tr('N°', 'ID'), tr('Nom', 'Name'), tr('Adresse Bluetooth', 'Bluetooth address'),
             tr('Plante', 'Plant'), tr('État', 'Status'), tr('Dernier relevé enregistré', 'Last stored reading'),
             tr('Version observée', 'Observed firmware')], [50, 170, 170, 140, 180, 170, 170]):
        table.heading(column, text=title)
        table.column(column, width=width, minwidth=45, stretch=True)
    scrollbar = ttk.Scrollbar(frame, orient='vertical', command=table.yview)
    horizontal = ttk.Scrollbar(frame, orient='horizontal', command=table.xview)
    table.configure(yscrollcommand=scrollbar.set, xscrollcommand=horizontal.set)
    frame.grid_rowconfigure(0, weight=1)
    frame.grid_columnconfigure(0, weight=1)
    table.grid(row=0, column=0, sticky='nsew')
    scrollbar.grid(row=0, column=1, sticky='ns')
    horizontal.grid(row=1, column=0, sticky='ew')
    notice = tk.StringVar()
    tk.Label(window, textvariable=notice, wraplength=760, justify='left').pack(fill='x', padx=12, pady=8)
    items = []
    ready = False
    def load():
        nonlocal items, ready
        try:
            items = read_inventory(database.DB_PATH)
            if os.environ.get('BOTANEO_DEMO') == '1':
                # Demo must never inspect the real sensor metadata cache.
                for item in items:
                    item['firmware'] = None
            else:
                from capteur_infos import lire_infos
                for item in items:
                    info = lire_infos(item['address']) if item['address'] else {}
                    item['firmware'] = info.get('firmware')
                    item['firmware_at'] = info.get('firmware_lu_le')
        except Exception:
            items = []
            ready = False
            table.delete(*table.get_children())
            notice.set(tr('Impossible de lire les capteurs enregistrés.', 'Unable to read registered sensors.'))
            return
        ready = True
        render()
    def render(*_):
        table.delete(*table.get_children())
        status = next((key for key, label in choices if label == selected.get()), 'all')
        for row in filter_inventory(items, query.get(), status):
            state = tr('Fiche ancienne', 'Retired record') if not row['active'] else tr('Fiche active', 'Active record')
            if row['duplicate_active']:
                state += tr(' · doublon actif', ' · active duplicate')
            plant = row['plant'] if row['plant'] else (tr('Sans plante', 'Unassigned') if row['plant_id'] is None else tr('Plante introuvable', 'Plant not found'))
            firmware = row.get('firmware') or tr('Non disponible', 'Unavailable')
            if row.get('firmware_at'):
                firmware += ' · ' + row['firmware_at']
            table.insert('', 'end', values=(row['id'], row['name'], row['address'],
                         plant, state,
                         row['last_measurement'] or tr('Non disponible', 'Unavailable'), firmware))
        notice.set(tr('État de la fiche PC, indépendant de la collecte Raspberry ou ESP32. Dernier relevé enregistré, pas dernier contact ; anciens enregistrements conservés.',
                      'PC record status is independent of Raspberry or ESP32 collection. Last stored reading is not last contact; retired records are preserved.'))
    query.trace_add('write', render)
    select.bind('<<ComboboxSelected>>', render)
    buttons = tk.Frame(window)
    buttons.pack(fill='x', padx=12, pady=6)
    def export():
        if not ready:
            messagebox.showerror(tr('Export impossible', 'Export failed'), tr('Actualisez d’abord l’inventaire.', 'Refresh the inventory first.'), parent=window)
            return
        if not messagebox.askokcancel(tr('Inventaire privé', 'Private inventory'),
                tr('Ce fichier contient les adresses Bluetooth et les noms des plantes. Conservez-le dans un endroit privé.',
                   'This file contains Bluetooth addresses and plant names. Keep it in a private place.'), parent=window):
            return
        name = filedialog.asksaveasfilename(parent=window, defaultextension='.json',
                                             filetypes=[('JSON', '*.json')])
        if not name:
            return
        try:
            Path(name).write_text(json.dumps(snapshot(items), ensure_ascii=False, indent=2), encoding='utf-8')
        except OSError:
            messagebox.showerror(tr('Export impossible', 'Export failed'), tr('Le fichier n’a pas pu être écrit.', 'The file could not be written.'), parent=window)
            return
        messagebox.showinfo(tr('Inventaire exporté', 'Inventory exported'), tr('Fichier privé créé.', 'Private file created.'), parent=window)
    def compare():
        if not ready:
            messagebox.showerror(tr('Comparaison impossible', 'Comparison failed'), tr('Actualisez d’abord l’inventaire.', 'Refresh the inventory first.'), parent=window)
            return
        name = filedialog.askopenfilename(parent=window, filetypes=[('JSON', '*.json')])
        if not name:
            return
        try:
            path = Path(name)
            if path.stat().st_size > 10_000_000:
                raise ValueError('oversized')
            findings = compare_snapshot(json.loads(path.read_text(encoding='utf-8')), items)
        except (OSError, ValueError, TypeError, UnicodeError):
            messagebox.showerror(tr('Comparaison impossible', 'Comparison failed'), tr('Fichier illisible ou format non reconnu.', 'Unreadable file or unknown format.'), parent=window)
            return
        labels = {'added': tr('nouvelle fiche active', 'new active record'), 'missing': tr('fiche active absente', 'active record missing'),
                  'changed': tr('nom ou plante différent', 'name or plant differs'), 'ambiguous': tr('adresse absente ou ambiguë', 'missing or ambiguous address')}
        lines = [f'{address or "—"} : {labels[status]}' for address, status in findings]
        result = tk.Toplevel(window)
        result.title(tr('Comparaison des inventaires', 'Inventory comparison'))
        result.geometry('640x400')
        text = tk.Text(result, wrap='word')
        text.pack(fill='both', expand=True, padx=12, pady=12)
        text.insert('1.0', tr('Comparaison indicative des fiches actives ; aucune modification effectuée. Les adresses ne prouvent pas l’identité. Les historiques et collecteurs ne sont pas comparés.\n\n',
                            'Indicative comparison of active records; nothing was changed. Addresses do not prove identity. History and collectors are not compared.\n\n') +
                    ('\n'.join(lines) if lines else tr('Aucune différence détectée.', 'No difference detected.')))
        text.configure(state='disabled')
        harmoniser(result, palette)
    tk.Button(buttons, text=tr('Exporter', 'Export'), command=export).pack(side='left')
    tk.Button(buttons, text=tr('Comparer', 'Compare'), command=compare).pack(side='left', padx=6)
    tk.Button(buttons, text=tr('Actualiser', 'Refresh'), command=load).pack(side='right')
    harmoniser(window, palette)
    load()
    return window
