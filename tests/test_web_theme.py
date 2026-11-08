from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'raspberry/collector'),str(ROOT/'raspberry'),str(ROOT/'_app')]
from web_theme import selected,decorate,preference_cookie,JS
import web_status
from web_login import login_page


class ThemeTests(unittest.TestCase):
    def test_same_default_in_all_browsers(self):
        self.assertEqual(selected('/'),'light')
        self.assertEqual(selected('/','gruterra_theme=invalid'),'light')

    def test_saved_and_explicit_preference(self):
        self.assertEqual(selected('/','gruterra_theme=dark'),'dark')
        self.assertEqual(selected('/?theme=light','gruterra_theme=dark'),'light')

    def test_all_pages_both_languages_both_themes(self):
        for path,template in [('/',web_status.HTML),('/weather',web_status.WEATHER_HTML),('/garden',web_status.GARDEN_HTML),('/login',login_page('fr','fictional'))]:
            for lang in ('fr','en'):
                for theme in ('light','dark'):
                    page=decorate(template,path+'?theme='+theme,'',lang)
                    self.assertIn('data-theme="'+theme+'"',page)
                    self.assertIn('data-theme-choice="dark"',page)
                    self.assertIn('src="/theme.js"',page)
                    self.assertEqual(page.count('id="gruterra-theme"'),1)

    def test_graph_colors_are_theme_variables(self):
        page=decorate(web_status.HTML,'/?theme=dark')
        self.assertIn("stroke:'var(--grid)'",page)
        self.assertIn("fill:'var(--accent)'",page)
        self.assertNotIn("stroke:'#326b47'",page)

    def test_palette_and_graph_never_modify_data(self):
        self.assertNotIn('fetch(',JS)
        self.assertIn('event.preventDefault()',JS)
        self.assertIn('document.documentElement.dataset.theme',JS)
        self.assertNotIn('location.href=',JS)

    def test_login_next_route_preserved_and_escaped(self):
        page=decorate(login_page('en','fictional'),'/login?next=%2Fgarden&theme=dark','','en')
        self.assertIn('next=%2Fgarden',page)
        self.assertIn('Appearance',page)
        self.assertNotIn('https://evil.invalid',decorate(login_page('fr','x'),'/login?next=https://evil.invalid'))

    def test_cookie_is_only_appearance_not_session(self):
        cookie=preference_cookie('/?theme=dark')
        self.assertIn('gruterra_theme=dark',cookie)
        self.assertNotIn('gruterra_session',cookie)
        self.assertIn('; Secure',preference_cookie('/','',True))

    def test_text_and_button_contrast_in_both_palettes(self):
        def luminance(color):
            parts=[int(color[i:i+2],16)/255 for i in (1,3,5)]
            linear=[v/12.92 if v<=.04045 else ((v+.055)/1.055)**2.4 for v in parts]
            return sum(v*w for v,w in zip(linear,(.2126,.7152,.0722)))
        for foreground,background in [('#223228','#f0f3eb'),('#526458','#f0f3eb'),('#ffffff','#356644'),('#e8f0ea','#1b2521'),('#b1c1b7','#1b2521'),('#111816','#82c990')]:
            a,b=sorted((luminance(foreground),luminance(background)))
            self.assertGreaterEqual((b+.05)/(a+.05),4.5)


if __name__=='__main__':unittest.main()
