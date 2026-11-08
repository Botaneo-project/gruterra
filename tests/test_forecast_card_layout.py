import tkinter as tk
import unittest
from unittest.mock import patch
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from prevision_resume_ui import render
from ui_palette import THEME_CLAIR,THEME_SOMBRE
from i18n import utiliser_langue,traduire_courant as t
from meteo_synthese import cle_picto


class ForecastCardsTests(unittest.TestCase):
    def test_no_empty_cells_or_clipped_range_in_both_themes_and_languages(self):
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        for palette in (THEME_CLAIR,THEME_SOMBRE):
            for language in ('fr','en'):
                with utiliser_langue(language),patch('socket.socket',side_effect=AssertionError('No network')):
                    window=tk.Toplevel(root)
                    items=[('pluie',t('rain_2h'),'0 mm',palette['BLUE']),('pluie',t('forecast_intensity_label'),'0 mm/h',palette['BLUE']),
                           ('temperature',t('temperature'),'12.9 °C → 13.5 °C',palette['ORANGE']),('vent',t('wind'),'15.9 km/h',palette['BLUE']),
                           ('rafale',t('gusts'),'33.5 km/h',palette['BLUE']),('ciel',t('sky'),'sec prévu' if language=='fr' else 'dry forecast',palette['TEXT'])]
                    grid=render(window,items,palette)
                    for width in (2100,1100,650,380,1100):
                        window.geometry(f'{width}x900');window.update()
                        self.assertEqual(len(grid.winfo_children()),6)
                        columns={int(tile.grid_info()['column']) for tile in grid.forecast_tiles}
                        self.assertEqual(len(columns),6 if width==2100 else 3 if width==1100 else 2 if width==650 else 1)
                        for tile in grid.forecast_tiles:
                            labels=[w for child in tile.winfo_children() for w in child.winfo_children() if isinstance(w,tk.Label)]
                            for label in labels:
                                self.assertEqual(label.winfo_height(),label.winfo_reqheight())
                                self.assertLessEqual(label.winfo_rooty()+label.winfo_height(),tile.winfo_rooty()+tile.winfo_height())
                        self.assertIn('12.9 °C → 13.5 °C',[w.cget('text') for child in grid.forecast_tiles[2].winfo_children() for w in child.winfo_children() if isinstance(w,tk.Label)])
                    window.destroy();root.update()

    def test_icon_identity_french_english_and_subscript(self):
        for title,expected in [('🌬️ CO₂','co2'),('CO2','co2'),('🔊 Bruit','bruit'),('Noise','bruit'),('💧 Humidité','humidite'),('Humidity','humidite'),('Pression','pression'),('Pressure','pression'),('Température','temperature')]:
            self.assertEqual(cle_picto(title),expected)


if __name__=='__main__':unittest.main()
