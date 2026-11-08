"""Shared main-interface palettes; no Tk window or configuration side effects."""

THEME_CLAIR = {'BG': '#E4EAE1',
 'CARD': '#F0F3EB',
 'TEXT': '#223228',
 'SECONDARY': '#526458',
 'GREEN': '#356644',
 'LIGHT_GREEN': '#DBE7DA',
 'ORANGE': '#8D571A',
 'LIGHT_ORANGE': '#F0E7D6',
 'RED': '#A13B3B',
 'LIGHT_RED': '#F8E1E0',
 'BORDER': '#BACABC',
 'BLUE': '#315E83',
 'LIGHT_BLUE': '#DDE7ED'}

THEME_SOMBRE = {'BG': '#111816',
 'CARD': '#1B2521',
 'TEXT': '#E8F0EA',
 'SECONDARY': '#9FB0A6',
 'GREEN': '#82C990',
 'LIGHT_GREEN': '#203B2A',
 'ORANGE': '#F0B35D',
 'LIGHT_ORANGE': '#3B2C1C',
 'RED': '#EF7979',
 'LIGHT_RED': '#3A2224',
 'BORDER': '#30423A',
 'BLUE': '#8DBAF0',
 'LIGHT_BLUE': '#203044'}


def history_palette(dark=False):
    base = THEME_SOMBRE if dark else THEME_CLAIR
    return {**base, 'GRID': base['BORDER'],
            'PURPLE': '#B8A7F4' if dark else '#6B55A3',
            'WATER': '#65C7FF' if dark else '#247AA4'}


def readable_text(background):
    value = background.lstrip('#')
    channels = [int(value[index:index+2], 16)/255 for index in (0, 2, 4)]
    linear = [channel/12.92 if channel<=0.04045 else ((channel+0.055)/1.055)**2.4 for channel in channels]
    luminance = sum(channel*weight for channel,weight in zip(linear, (0.2126,0.7152,0.0722)))
    return '#000000' if (luminance+0.05)/0.05 >= 1.05/(luminance+0.05) else '#FFFFFF'


def graph_palette(base):
    """Complete graph colors from the actual containing view, not saved settings."""
    return {**history_palette(readable_text(base['BG']) == '#FFFFFF'), **base}


def draw_settings_icon(parent, palette):
    """Simple adjustment sliders, independent of emoji fonts."""
    import tkinter as tk
    icon=tk.Canvas(parent,width=26,height=26,bg=palette['BG'],highlightthickness=0)
    icon.pack(side='left')
    for y,x in SETTINGS_SLIDERS:
        icon.create_line(2,y,24,y,fill=palette['TEXT'],width=2)
        icon.create_oval(x-3,y-3,x+3,y+3,fill=palette['BG'],outline=palette['TEXT'],width=2)
    return icon


def polish_controls(widget, palette):
    """Style small forms without changing commands, values, focus or section colours."""
    import tkinter as tk
    from tkinter import ttk
    palette=graph_palette(palette)
    def visit(item):
        if isinstance(item,(ttk.Treeview,ttk.Combobox)):
            from meteo_nappes import harmoniser
            harmoniser(item,palette)
        elif isinstance(item,ttk.Widget):
            # ttk.Entry also inherits tk.Entry, but does not accept Tk bg/fg options.
            if isinstance(item,ttk.Entry) and not isinstance(item,ttk.Spinbox):
                style=ttk.Style(item);prefix='Gruterra'+palette['BG'].lstrip('#')
                field=prefix+'.Entry.field';name=prefix+'.TEntry'
                if field not in style.element_names():style.element_create(field,'from','clam','Entry.field')
                style.layout(name,[(field,{'sticky':'nswe','children':[
                    ('Entry.padding',{'sticky':'nswe','children':[('Entry.textarea',{'sticky':'nswe'})]})]})])
                style.configure(name,fieldbackground=palette['BG'],foreground=palette['TEXT'],
                                insertcolor=palette['TEXT'],bordercolor=palette['BORDER'])
                style.map(name,fieldbackground=[('readonly',palette['BG']),('disabled',palette['BG'])],
                          foreground=[('readonly',palette['TEXT']),('disabled',palette['SECONDARY'])])
                item.configure(style=name)
        elif isinstance(item,tk.Button):
            current=str(item.cget('background'))
            if current in (palette['GREEN'],palette['RED'],palette['ORANGE']):
                background,foreground=current,readable_text(current)
            elif current==palette['LIGHT_GREEN']:
                background,foreground=current,palette['GREEN']
            else:
                background,foreground=palette['LIGHT_BLUE'],palette['BLUE']
            item.configure(bg=background,fg=foreground,activebackground=palette['CARD'],
                           activeforeground=palette['TEXT'],disabledforeground=palette['SECONDARY'],
                           relief='flat',borderwidth=0,padx=6,pady=3,highlightthickness=1,
                           highlightbackground=palette['BORDER'],highlightcolor=palette['BLUE'])
        elif isinstance(item,(tk.Entry,tk.Text,tk.Listbox)):
            item.configure(bg=palette['BG'],fg=palette['TEXT'],
                           selectbackground=palette['LIGHT_BLUE'],selectforeground=palette['TEXT'],
                           relief='flat',highlightthickness=1,highlightbackground=palette['BORDER'],
                           highlightcolor=palette['BLUE'])
            if isinstance(item,(tk.Entry,tk.Text)):
                item.configure(insertbackground=palette['TEXT'])
        elif isinstance(item,tk.Menubutton):
            item.configure(bg=palette['LIGHT_BLUE'],fg=palette['BLUE'],relief='flat',borderwidth=0,
                           activebackground=palette['CARD'],activeforeground=palette['TEXT'])
        for child in item.winfo_children():visit(child)
    visit(widget)


def recolor_widgets(widget, old, new):
    """Update existing widgets without destroying forms or changing their values."""
    import tkinter as tk
    from tkinter import ttk
    old=graph_palette(old);new=graph_palette(new)
    replacements={value:new[key] for key,value in old.items() if key in new}
    def visit(item):
        if isinstance(item,ttk.Widget):
            from meteo_nappes import harmoniser
            if isinstance(item,(ttk.Treeview,ttk.Combobox)):harmoniser(item,new)
        else:
            for option in ('background','foreground','activebackground','activeforeground','selectbackground','selectforeground','insertbackground','highlightbackground','highlightcolor','selectcolor'):
                try:
                    color=str(item.cget(option))
                    if color in replacements:item.configure(**{option:replacements[color]})
                except tk.TclError:pass
        if isinstance(item,tk.Button) and str(item.cget('background'))==new['GREEN']:
            item.configure(fg=readable_text(new['GREEN']))
        if isinstance(item,tk.Canvas):
            for mark in item.find_all():
                for option in ('fill','outline'):
                    try:
                        color=str(item.itemcget(mark,option))
                        if color in replacements:item.itemconfigure(mark,**{option:replacements[color]})
                    except tk.TclError:pass
        for child in item.winfo_children():visit(child)
    visit(widget)


SETTINGS_SLIDERS = ((5,9),(13,18),(21,11))


def apply_settings_button(button, text, palette):
    """Same sliders mark as the Settings heading, with transparent background."""
    import tkinter as tk
    size=16
    image=tk.PhotoImage(master=button,width=size,height=size)
    for y,knob in SETTINGS_SLIDERS:
        for py in range(size):
            for px in range(size):
                x=(px+.5)*26/size-.5
                yy=(py+.5)*26/size-.5
                distance=((x-knob)**2+(yy-y)**2)**.5
                ring=2.2 <= distance <= 4
                rail=2<=x<=24 and abs(yy-y)<=.6 and distance>=3
                if ring or rail:image.put(palette['TEXT'],(px,py))
    while text and not text[0].isalnum():text=text[1:]
    button.configure(image=image,text=text,compound='left')
    button._gruterra_settings_image=image
