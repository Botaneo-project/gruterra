"""Compact local-weather overview; source selection and collection stay outside UI."""
import tkinter as tk
from i18n import traduire_courant as t
from meteo_synthese import dessiner_picto


def render(parent, items, palette, *, title, subtitle, format_date,
           history_title, history_text, history_scope):
    bg, card, fg, muted = (palette[k] for k in ('BG', 'CARD', 'TEXT', 'SECONDARY'))
    frame = tk.Frame(parent, bg=card, highlightbackground=palette['BORDER'], highlightthickness=1)
    frame.pack(fill='x', padx=20, pady=6)
    tk.Label(frame, text=title, bg=card, fg=palette['GREEN'], font=('Segoe UI', 12, 'bold'), anchor='w').pack(fill='x', padx=12, pady=(9, 3))
    grid = tk.Frame(frame, bg=card); grid.pack(fill='x', padx=8)
    tiles = []
    labels = []
    for item in items:
        info = item['info']; color = item['color'] if info['etat']=='ok' else muted
        tile = tk.Frame(grid, bg=bg)
        icon = tk.Frame(tile, bg=bg); icon.pack(side='left', padx=(6, 0))
        dessiner_picto(icon, info['cle'], color, bg)
        content = tk.Frame(tile, bg=bg); content.pack(side='left', fill='x', expand=True, padx=(0, 6), pady=1)
        label = str(item['title']).lstrip()
        while label and not label[0].isalnum():
            label = label[1:]
        labels.append(label)
        value = tk.Label(content, text=info['texte'], bg=bg, fg=fg if info['etat'] == 'ok' else muted, font=('Segoe UI', 13, 'bold') if info['etat']=='ok' else ('Segoe UI', 9), anchor='w')
        value.pack(fill='x')
        caption = tk.Label(content, text=label, bg=bg, fg=muted, font=('Segoe UI', 9),
                           anchor='w', justify='left', width=1)
        caption.pack(fill='x')
        caption.bind('<Configure>', lambda event: event.widget.configure(wraplength=max(1, event.width - 4)))
        tiles.append(tile)
    layout = [None]
    def reflow(event=None):
        columns = 4 if grid.winfo_width() >= 760 else 2 if grid.winfo_width() >= 390 else 1
        if layout[0] == columns: return
        layout[0] = columns
        for col in range(4): grid.columnconfigure(col, weight=1 if col<columns else 0, uniform='weather' if col<columns else '')
        for i, tile in enumerate(tiles): tile.grid(row=i//columns, column=i%columns, sticky='nsew', padx=3, pady=3)
    grid.bind('<Configure>', reflow); reflow()
    rain = tk.Label(frame, text=history_title+' · '+history_text, bg=card, fg=fg,
                    justify='left', anchor='w', font=('Segoe UI', 9), wraplength=700)
    rain.pack(fill='x', padx=12, pady=(5, 2))
    last_width = [None]
    def wrap(event):
        width=max(180,event.width-8)
        if last_width[0] != width:
            last_width[0]=width; rain.configure(wraplength=width)
    rain.bind('<Configure>', wrap)
    details = tk.Frame(frame, bg=card)
    expanded = [False]
    toggle = tk.Button(frame, text=t('weather_details_show'), bg=card, fg=palette['BLUE'],
                       activebackground=bg, activeforeground=fg, relief='flat', anchor='w', cursor='hand2')
    toggle.pack(fill='x', padx=10, pady=(0, 6))
    def toggle_details():
        expanded[0] = not expanded[0]
        if expanded[0]: details.pack(fill='x', padx=12, pady=(0, 8))
        else: details.pack_forget()
        toggle.configure(text=t('weather_details_hide') if expanded[0] else t('weather_details_show'))
    toggle.configure(command=toggle_details)
    lines = [subtitle, t('weather_rain_period_help')]
    groups = {}
    for index, (item, label) in enumerate(zip(items, labels)):
        info = item['info']
        source, date = info.get('source'), info.get('date')
        # Share displayed provenance only when both fields are available and equal.
        key = (source, date) if source and date else (index,)
        if key not in groups:
            heading = []
            if source:
                heading.append(t('weather_measurement_source').format(source=source))
            if date:
                heading.append(t('weather_measurement_time').format(date=format_date(date)))
            groups[key] = (heading, [])
        parts = [label, info['texte']]
        if info.get('explication'):
            parts.append(info['explication'])
        groups[key][1].append(' · '.join(parts))
    for heading, measurements in groups.values():
        if heading:
            lines.append(' · '.join(heading))
        lines.append('  •  '.join(measurements))
    lines.append(history_scope)
    description = tk.Label(details, text='\n'.join(lines), bg=card, fg=fg, justify='left', anchor='w', wraplength=700)
    description.pack(fill='x')
    detail_width=[None]
    def wrap_details(event):
        width=max(180,event.width-8)
        if detail_width[0] != width:
            detail_width[0]=width; description.configure(wraplength=width)
    description.bind('<Configure>',wrap_details)
    frame.weather_tiles=tiles; frame.weather_details=details; frame.weather_toggle=toggle
    return frame
