"""Balanced forecast cards, with natural height and no empty placeholders."""
import tkinter as tk
from meteo_synthese import dessiner_picto


def render(parent, items, palette):
    grid=tk.Frame(parent,bg=palette['LIGHT_BLUE'])
    grid.pack(fill='x',padx=9,pady=5)
    tiles=[]
    for field,title,value,color in items:
        tile=tk.Frame(grid,bg=palette['CARD'])
        icon=tk.Frame(tile,bg=palette['CARD']);icon.pack(side='left',padx=(9,4),pady=7)
        dessiner_picto(icon,field,color,palette['CARD'])
        content=tk.Frame(tile,bg=palette['CARD']);content.pack(side='left',fill='x',expand=True,padx=(0,9),pady=6)
        while title and not title[0].isalnum():title=title[1:]
        tk.Label(content,text=title,font=('Segoe UI',9),fg=palette['SECONDARY'],bg=palette['CARD'],anchor='w').pack(fill='x')
        label=tk.Label(content,text=value,font=('Segoe UI',12,'bold'),fg=color,bg=palette['CARD'],anchor='w',justify='left',wraplength=240)
        label.pack(fill='x')
        # Recompute only on actual width changes; avoid Configure feedback loops.
        last=[None]
        def wrap(event,w=label,state=last):
            width=max(100,event.width-2)
            if width!=state[0]:state[0]=width;w.configure(wraplength=width)
        content.bind('<Configure>',wrap)
        tiles.append(tile)
    previous=[None]
    def reflow(event=None):
        width=grid.winfo_width()
        columns=6 if width>=1560 else 3 if width>=810 else 2 if width>=510 else 1
        if previous[0]==columns:return
        previous[0]=columns
        for col in range(6):grid.columnconfigure(col,weight=1 if col<columns else 0,uniform='forecast' if col<columns else '')
        for index,tile in enumerate(tiles):tile.grid(row=index//columns,column=index%columns,sticky='nsew',padx=3,pady=3)
    grid.bind('<Configure>',reflow);reflow()
    grid.forecast_tiles=tiles
    return grid
