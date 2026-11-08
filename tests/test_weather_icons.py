import ast
from pathlib import Path
import tkinter as tk
import unittest
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from meteo_synthese import dessiner_picto
from ui_palette import THEME_CLAIR,THEME_SOMBRE
from i18n import utiliser_langue,traduire_courant as t


class WeatherIconTests(unittest.TestCase):
    def test_pressure_and_co2_marks_fit_existing_tiles_and_follow_theme(self):
        source=Path(__file__).resolve().parents[1]/'_app/interface.py'
        tree=ast.parse(source.read_text(encoding='utf-8'))
        functions=[n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name in ('style_valeur_netatmo','creer_valeur_netatmo')]
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        for palette in (THEME_CLAIR,THEME_SOMBRE):
            for lang in ('fr','en'):
                with utiliser_langue(lang):
                    env=dict(palette,tk=tk,t=t)
                    exec(compile(ast.Module(body=functions,type_ignores=[]),str(source),'exec'),env)
                    window=tk.Toplevel(root);window.geometry('950x180')
                    for title,value in [('Pression' if lang=='fr' else 'Pressure','1016 hPa'),('🌬️ CO₂','600 ppm'),('Temperature','21.8 °C'),('Humidity','67 %'),('Noise','43 dB')]:
                        env['creer_valeur_netatmo'](window,title,value)
                    window.update()
                    for tile,title in zip(window.winfo_children(),('Pression' if lang=='fr' else 'Pressure','CO₂','Temperature','Humidity','Noise')):
                        heading=next(w for w in tile.winfo_children() if isinstance(w,tk.Frame))
                        canvas=next(w for w in heading.winfo_children() if isinstance(w,tk.Canvas))
                        self.assertTrue(canvas.winfo_ismapped())
                        self.assertEqual(int(canvas.cget('width')),30)
                        self.assertEqual(int(canvas.cget('height')),28)
                        labels=[w for w in heading.winfo_children() if isinstance(w,tk.Label)]
                        self.assertEqual(len(labels),1)
                        self.assertEqual(tuple(root.tk.splitlist(labels[0].cget('font'))),('Segoe UI','9','bold'))
                        self.assertLessEqual(heading.winfo_y()+heading.winfo_height(),tile.winfo_height())
                        for item in canvas.find_all():
                            option='fill' if canvas.type(item) in ('text','line') else 'outline'
                            self.assertEqual(canvas.itemcget(item,option),env['style_valeur_netatmo'](title,'1')[1])
                        if any(canvas.type(i)=='text' for i in canvas.find_all()):
                            box=canvas.bbox('all');self.assertGreaterEqual(box[0],0);self.assertLessEqual(box[2],30)
                    window.destroy();root.update()


if __name__=='__main__':unittest.main()
