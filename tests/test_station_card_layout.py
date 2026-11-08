"""Regression for fixed 76px station tiles, with real UI functions and fake values."""
import ast
from pathlib import Path
import sys
import tkinter as tk
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from ui_palette import THEME_CLAIR,THEME_SOMBRE
from i18n import utiliser_langue,traduire_courant as t


class StationCardLayoutTests(unittest.TestCase):
    def test_natural_height_no_fillers_and_complete_labels_when_enlarged(self):
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        errors=[];root.report_callback_exception=lambda *args:errors.append(args[0].__name__)
        source=Path(__file__).resolve().parents[1]/'_app/interface.py'
        nodes=[n for n in ast.parse(source.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name in ('style_valeur_netatmo','creer_valeur_netatmo','creer_ligne_netatmo_compacte')]
        for scale in (1.333333,2.666667):
            root.tk.call('tk','scaling',scale)
            for language in ('fr','en'):
                for palette in (THEME_CLAIR,THEME_SOMBRE):
                    with utiliser_langue(language),patch('socket.socket',side_effect=AssertionError('No network')):
                        env=dict(palette,tk=tk,t=t);exec(compile(ast.Module(body=nodes,type_ignores=[]),str(source),'exec'),env)
                        window=tk.Toplevel(root)
                        values=[(t('temperature'),'21.8 °C'),(t('weather_rain_period_24h'),'12.4 mm'),('CO₂','1095 ppm')]
                        row=env['creer_ligne_netatmo_compacte'](window,values)
                        second=env['creer_ligne_netatmo_compacte'](window,[('Pression','1016.7 hPa'),(t('weather_rain_period_1h'),t('interface_text_5146'))])
                        for width in (900,620,380,1400,900):
                            window.geometry(f'{width}x1100');window.update()
                            self.assertEqual(len(row.winfo_children()),3)
                            self.assertEqual(len(second.winfo_children()),2)
                            for group in (row,second):
                                for tile in group.winfo_children():
                                    self.assertTrue(tile.winfo_ismapped())
                                    self.assertLessEqual(tile.winfo_x()+tile.winfo_width(),group.winfo_width())
                                    for child in tile.winfo_children():
                                        self.assertEqual(child.winfo_height(),child.winfo_reqheight())
                                        self.assertLessEqual(child.winfo_y()+child.winfo_height(),tile.winfo_height())
                                    for heading in (w for w in tile.winfo_children() if isinstance(w,tk.Frame)):
                                        self.assertLessEqual(heading.winfo_width(),tile.winfo_width())
                                        for label in (w for w in heading.winfo_children() if isinstance(w,tk.Label)):
                                            self.assertEqual(label.winfo_height(),label.winfo_reqheight())
                        window.destroy();root.update()
        self.assertFalse(errors)


if __name__=='__main__':unittest.main()
