"""Home toolbar layout and secondary menu; no application or data dependencies."""
import tkinter as tk


def more_button(parent, actions, text, palette):
    button=tk.Menubutton(parent,text=text,relief='flat',borderwidth=0,
                         cursor='hand2',takefocus=True,direction='below',padx=8,pady=3)
    menu=tk.Menu(button,tearoff=False)
    button.configure(menu=menu)
    for label,command in actions:menu.add_command(label=label,command=command)
    def update(text,labels,palette):
        button.configure(text=text,bg=palette['CARD'],fg=palette['TEXT'],
                         activebackground=palette['LIGHT_GREEN'],activeforeground=palette['TEXT'])
        menu.configure(bg=palette['CARD'],fg=palette['TEXT'],
                       activebackground=palette['LIGHT_BLUE'],activeforeground=palette['TEXT'])
        for index,label in enumerate(labels):menu.entryconfigure(index,label=label)
    button.update_more=update
    button.more_menu=menu
    update(text,[label for label,_ in actions],palette)
    return button


def arrange(toolbar, controls, status):
    """Wrap only visible actions, keeping the automatic schedule on its own line."""
    for child in (*controls,status):child.pack_forget()
    previous=[None];status_width=[None]
    def layout(event=None):
        if not toolbar.winfo_exists():return
        width=toolbar.winfo_width()
        if width<2:return
        wrap=max(160,width-8)
        if status_width[0]!=wrap:
            status_width[0]=wrap;status.configure(wraplength=wrap,anchor='w',justify='left')
        sizes=tuple((w.winfo_reqwidth(),w.winfo_reqheight()) for w in controls)
        signature=(width,sizes,status.winfo_reqheight())
        if previous[0]==signature:return
        previous[0]=signature
        x=y=row_height=0
        for child,(w,h) in zip(controls,sizes):
            if x and x+w>width:
                y+=row_height;x=row_height=0
            child.place(x=x,y=y+3)
            x+=w+8;row_height=max(row_height,h+6)
        status.place(x=0,y=y+row_height+3,width=width)
        height=y+row_height+status.winfo_reqheight()+6
        if int(toolbar.cget('height'))!=height:toolbar.configure(height=height)
    toolbar.bind('<Configure>',layout,add='+')
    status.bind('<Configure>',layout,add='+')
    for child in controls:child.bind('<Configure>',layout,add='+')
    toolbar.after_idle(layout)
    toolbar.refresh_toolbar=lambda:toolbar.after_idle(layout)
    return toolbar
