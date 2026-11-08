"""Readability and form-state checks; no application configuration or network."""
import tkinter as tk
from tkinter import ttk
import unittest
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from ui_palette import THEME_CLAIR,THEME_SOMBRE,polish_controls,draw_settings_icon,history_palette,apply_settings_button


def contrast(a,b):
    def lum(color):
        channels=[int(color[i:i+2],16)/255 for i in (1,3,5)]
        channels=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in channels]
        return sum(v*w for v,w in zip(channels,(.2126,.7152,.0722)))
    x,y=sorted((lum(a),lum(b)))
    return (y+.05)/(x+.05)


class SoftLightFormsTests(unittest.TestCase):
    def test_small_text_contrast_and_graph_surfaces(self):
        for palette in (THEME_CLAIR,THEME_SOMBRE):
            for foreground,background in [('TEXT','CARD'),('SECONDARY','BG'),('BLUE','LIGHT_BLUE'),('GREEN','LIGHT_GREEN'),('ORANGE','LIGHT_ORANGE')]:
                self.assertGreaterEqual(contrast(palette[foreground],palette[background]),4.5,(foreground,background))
        self.assertNotEqual(THEME_CLAIR['CARD'],'#FFFFFF')
        self.assertEqual(history_palette(False)['BG'],THEME_CLAIR['BG'])

    def test_controls_preserve_values_commands_and_disabled_state(self):
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        for palette in (THEME_CLAIR,THEME_SOMBRE):
            window=tk.Toplevel(root);window.geometry('620x450')
            pressed=[]
            button=tk.Button(window,text='Action',command=lambda:pressed.append(True));button.pack()
            disabled=tk.Button(window,text='Disabled',state='disabled');disabled.pack()
            entry=tk.Entry(window);entry.insert(0,'Valeur conservée');entry.pack()
            native_entry=ttk.Entry(window);native_entry.insert(0,'Champ conservé');native_entry.pack()
            table=ttk.Treeview(window,columns=('value',),show='headings',height=1);table.heading('value',text='Association');table.insert('','end',values=('Fictive',));table.pack()
            report=tk.Text(window,height=2);report.insert('1.0','Rapport fictif');report.configure(state='disabled');report.pack()
            choice=ttk.Combobox(window,state='readonly',values=['A','B']);choice.set('B');choice.pack()
            listing=tk.Listbox(window,height=1);listing.insert('end','Association fictive');listing.pack()
            heading=tk.Frame(window,bg=palette['CARD']);heading.pack();icon=draw_settings_icon(heading,{'BG':palette['CARD'],'TEXT':palette['TEXT']})
            polish_controls(window,palette);window.update()
            self.assertEqual(entry.get(),'Valeur conservée')
            self.assertEqual(native_entry.get(),'Champ conservé')
            self.assertEqual(ttk.Style(table).lookup(table.cget('style')+'.Heading','background'),palette['BG'])
            self.assertEqual(ttk.Style(table).lookup(table.cget('style')+'.Heading','foreground'),palette['TEXT'])
            self.assertEqual(report.get('1.0','end').strip(),'Rapport fictif')
            self.assertEqual(str(report.cget('state')),'disabled')
            self.assertEqual(choice.get(),'B')
            self.assertEqual(listing.get(0),'Association fictive')
            self.assertEqual(str(disabled.cget('state')),'disabled')
            self.assertEqual(button.cget('relief'),'flat')
            self.assertEqual(entry.cget('bg'),palette['BG'])
            self.assertEqual(report.cget('bg'),palette['BG'])
            self.assertEqual(ttk.Style(choice).lookup(choice.cget('style'),'fieldbackground'),palette['CARD'])
            self.assertEqual(icon.cget('background'),palette['CARD'])
            button.invoke();self.assertEqual(pressed,[True])
            window.destroy();root.update()

    def test_settings_button_keeps_action_and_icon_through_theme_and_language(self):
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        pressed=[];button=tk.Button(root,command=lambda:pressed.append(True))
        for palette in (THEME_CLAIR,THEME_SOMBRE):
            for text in ('⚙ Paramètres','⚙ Settings'):
                apply_settings_button(button,text,palette)
                self.assertEqual(button.cget('text'),text[2:])
                self.assertEqual(button.cget('compound'),'left')
                self.assertEqual(button._gruterra_settings_image.width(),16)
                self.assertEqual(button._gruterra_settings_image.height(),16)
                self.assertTrue(button._gruterra_settings_image.transparency_get(0,0))
        button.invoke();self.assertEqual(pressed,[True])


if __name__=='__main__':unittest.main()
