"""Fictional weather: compact overview, accessible source details and no collection."""
import sys
from pathlib import Path
import tkinter as tk
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from i18n import utiliser_langue
from ui_palette import THEME_CLAIR, THEME_SOMBRE
from meteo_resume_ui import render


class CompactWeatherTests(unittest.TestCase):
    def test_readable_compact_responsive_details_both_languages_and_themes(self):
        root=tk.Tk();root.withdraw();self.addCleanup(root.destroy)
        for language in ('fr','en'):
            for palette in (THEME_CLAIR,THEME_SOMBRE):
                with utiliser_langue(language),patch('socket.socket',side_effect=AssertionError('No network')):
                    window=tk.Toplevel(root);window.configure(bg=palette['BG'])
                    items=[{'title':title,'color':palette['BLUE'], 'info':{'cle':field,'etat':'ok','texte':value,'source':'Station fictive','date':'2026-10-26T12:00:00'}} for field,title,value in [
                        ('temperature','Temperature','14.7 °C'),('humidite','Humidity','75 %'),('pression','Pressure','1016.9 hPa'),
                        ('pluie_1h','Rain 1 h','0 mm'),('pluie_24h','Rain 24 h','2.4 mm'),('vent','Wind','2 km/h'),('rafale','Gust','6 km/h'),('direction_vent','Direction','225°')]]
                    # Zero is measured; unavailable remains a separate explicit state.
                    items[4]['info'].update(etat='absent',texte='Indisponible' if language=='fr' else 'Unavailable',source=None,date=None,explication='No rain gauge available')
                    items[2]['info']['date'] = '2026-10-26T11:00:00'
                    frame=render(window,items,palette,title='Météo locale' if language=='fr' else 'Local weather',subtitle='Source priority',format_date=str,history_title='Rain',history_text='No archived rainy period.',history_scope='An absence is not zero.')
                    for width in (1000,620,360,1000):
                        window.geometry(f'{width}x850');window.update()
                        self.assertFalse(frame.weather_details.winfo_ismapped())
                        for tile in frame.weather_tiles:
                            self.assertTrue(tile.winfo_ismapped())
                            self.assertGreaterEqual(tile.winfo_x(),0)
                            self.assertLessEqual(tile.winfo_x()+tile.winfo_width(),tile.master.winfo_width())
                        if width==1000:self.assertLess(frame.winfo_height(),230)
                    frame.weather_toggle.invoke();window.update()
                    self.assertTrue(frame.weather_details.winfo_ismapped())
                    text=next(w for w in frame.weather_details.winfo_children() if isinstance(w,tk.Label))
                    details = text.cget('text')
                    self.assertEqual(details.count('Station fictive'), 2)
                    self.assertEqual(details.count('2026-10-26T12:00:00'), 1)
                    self.assertIn('2026-10-26T11:00:00', details)
                    self.assertIn('avant chaque relevé' if language == 'fr' else 'before each reading', details)
                    self.assertIn('2026-10-26T12:00:00',text.cget('text'))
                    self.assertIn('No rain gauge available',text.cget('text'))
                    self.assertIn('0 mm',text.cget('text'))
                    self.assertEqual(text.cget('fg'),palette['TEXT'])
                    frame.weather_toggle.invoke();window.update()
                    self.assertFalse(frame.weather_details.winfo_ismapped())
                    window.destroy();root.update()


if __name__=='__main__':unittest.main()
