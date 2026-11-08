"""Real home-button definitions, mocked commands, no application startup or data."""
import ast
from pathlib import Path
import sys
import tkinter as tk
import unittest
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from ui_palette import THEME_CLAIR,THEME_SOMBRE,apply_settings_button
from home_toolbar import more_button,arrange
from i18n import utiliser_langue,traduire_courant as t


class HomeToolbarTests(unittest.TestCase):
    def test_actions_more_menu_layout_and_status_both_languages_themes_and_scales(self):
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        errors=[];root.report_callback_exception=lambda *args:errors.append(args[0].__name__)
        source=Path(__file__).resolve().parents[1]/'_app/interface.py'
        tree=ast.parse(source.read_text(encoding='utf-8'))
        buttons=[]
        for node in tree.body:
            if not isinstance(node,ast.Assign) or not isinstance(node.value,ast.Call):continue
            call=node.value
            if isinstance(call.func,ast.Attribute) and call.func.attr=='Button' and call.args and isinstance(call.args[0],ast.Name) and call.args[0].id=='toolbar':buttons.append(node)
        for scale in (1.333333,2.666667):
            root.tk.call('tk','scaling',scale)
            for language in ('fr','en'):
                for palette in (THEME_CLAIR,THEME_SOMBRE):
                    with utiliser_langue(language),patch('socket.socket',side_effect=AssertionError('No network')):
                        window=tk.Toplevel(root);window.geometry('900x850')
                        toolbar=tk.Frame(window,bg=palette['BG']);toolbar.pack(fill='x',padx=20)
                        env=dict(palette,tk=tk,t=t,toolbar=toolbar,theme_sombre_actif=palette is THEME_SOMBRE)
                        commands={}
                        for node in buttons:
                            for kw in node.value.keywords:
                                if kw.arg=='command' and isinstance(kw.value,ast.Name):commands.setdefault(kw.value.id,Mock());env[kw.value.id]=commands[kw.value.id]
                            exec(compile(ast.Module(body=[node],type_ignores=[]),str(source),'exec'),env)
                        apply_settings_button(env['settings_button'],t('settings'),palette)
                        statusvar=tk.StringVar(value='Auto 10:30 · tous les jours · en attente')
                        status=tk.Label(toolbar,textvariable=statusvar,bg=palette['BG'],fg=palette['SECONDARY'])
                        secondary=[env[k] for k in ('health_button','maintenance_button','about_button')]
                        more=more_button(toolbar,[(t(k),w.invoke) for k,w in zip(('health','maintenance','about'),secondary)],t('toolbar_more'),palette)
                        visible=[env[k] for k in ('sync_button','plants_view_button','add_plant_button','add_sensor_button','settings_button','refresh_button','theme_button')]+[more]
                        arrange(toolbar,visible,status)
                        for width in (900,1400,620,900):
                            window.geometry(f'{width}x850');window.update()
                            for widget in visible+[status]:
                                self.assertTrue(widget.winfo_ismapped())
                                self.assertGreaterEqual(widget.winfo_x(),0)
                                self.assertLessEqual(widget.winfo_x()+widget.winfo_width(),toolbar.winfo_width())
                                self.assertLessEqual(widget.winfo_y()+widget.winfo_height(),toolbar.winfo_height())
                            self.assertGreaterEqual(status.winfo_y(),max(w.winfo_y()+w.winfo_height() for w in visible))
                            self.assertTrue(all(not w.winfo_ismapped() for w in secondary))
                        self.assertEqual(int(more.more_menu.index('end')),2)
                        self.assertEqual([more.more_menu.entrycget(i,'label') for i in range(3)],[t(k) for k in ('health','maintenance','about')])
                        for i in range(3):more.more_menu.invoke(i)
                        for name in ('ouvrir_sante_systeme','ouvrir_maintenance','ouvrir_a_propos'):commands[name].assert_called_once()
                        commands['synchroniser'].assert_not_called()
                        env['sync_button'].configure(text='Synchronisation en cours…')
                        window.update()
                        for widget in visible:
                            self.assertLessEqual(widget.winfo_x()+widget.winfo_width(),toolbar.winfo_width())
                            self.assertLessEqual(widget.winfo_y()+widget.winfo_height(),status.winfo_y())
                        statusvar.set('Auto : synchronisation en cours · attente de la réponse');window.update()
                        window.destroy();root.update()
        self.assertFalse(errors)


if __name__=='__main__':unittest.main()
