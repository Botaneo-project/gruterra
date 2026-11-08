"""Explicit local draft decisions; no storage or network access."""
def ask_unsaved(parent,palette,*,save_text=None):
    import tkinter as tk
    from i18n import traduire_courant as t
    from ui_palette import polish_controls
    from ui_scroll_form import create
    from ui_action_flow import reflow_actions
    result=['stay']
    previous=parent.grab_current()
    dialog=tk.Toplevel(parent);dialog.title(t('draft_close_title'));dialog.transient(parent)
    dialog.configure(bg=palette['BG']);dialog.geometry('560x280');dialog.minsize(480,260)
    def choose(value):result[0]=value;dialog.destroy()
    body,actions=create(dialog,palette)
    tk.Label(body,text=t('draft_close_child_message' if save_text else 'draft_close_message'),bg=palette['BG'],fg=palette['TEXT'],
             justify='left',wraplength=480,font=('Segoe UI',10)).pack(fill='x',padx=20,pady=20)
    tk.Button(actions,text=save_text or t('save'),command=lambda:choose('save')).pack(side='left',padx=4)
    tk.Button(actions,text=t('draft_discard'),command=lambda:choose('discard')).pack(side='left',padx=4)
    stay=tk.Button(actions,text=t('draft_stay'),command=lambda:choose('stay'));stay.pack(side='right',padx=4)
    dialog.protocol('WM_DELETE_WINDOW',lambda:choose('stay'))
    dialog.bind('<Escape>',lambda event:choose('stay'))
    polish_controls(dialog,palette);reflow_actions(actions);dialog.grab_set();stay.focus_set()
    try:parent.wait_window(dialog)
    finally:
        if previous is not None and previous.winfo_exists():previous.grab_set()
    return result[0]


def close_with_draft(window,dirty,save,palette,*,save_text=None):
    if not dirty():window.destroy();return True
    choice=ask_unsaved(window,palette,save_text=save_text)
    if choice not in ('save','discard'):return False
    if choice=='save' and not save():return False
    if window.winfo_exists():window.destroy()
    return True
