import sys,unittest,tkinter as tk
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/'_app'))
sys.path.insert(0,str(ROOT/'tests'))
from test_plant_navigation import NavigationUiTests
from i18n import utiliser_langue
from ui_palette import history_palette

class ScrollTests(unittest.TestCase):
    def test_tabs_and_pixel_positions_stay_stable(self):
        root=tk.Tk();root.title('Gruterra — test fictif de stabilité');root.geometry('900x720')
        try:
            for language in ('fr','en'):
                for dark in (False,True):
                    with self.subTest(language=language,dark=dark),ExitStack() as stack:
                        stack.enter_context(utiliser_langue(language))
                        root.geometry('640x540' if dark else '900x720')
                        env=NavigationUiTests().fixture(stack);env.update(history_palette(dark))
                        from plant_workspace import Workspace
                        workspace=Workspace(root,env,lambda:None);workspace.pack(fill='both',expand=True)
                        root.update()
                        workspace.show('history');root.update()
                        origin=(workspace.tabs.winfo_rooty(),workspace.tabs.winfo_height(),root.geometry())
                        canvas=workspace.page._gruterra_scroll_canvas
                        canvas.yview_moveto(.25);root.update()
                        old=canvas.canvasy(0)
                        self.assertGreater(old,0)
                        workspace.show('light');root.update()
                        self.assertEqual((workspace.tabs.winfo_rooty(),workspace.tabs.winfo_height(),root.geometry()),origin)
                        light=workspace.page._gruterra_scroll_canvas
                        light.yview_moveto(.2);root.update();light_old=light.canvasy(0)
                        workspace.show('history');root.update()
                        self.assertAlmostEqual(workspace.page._gruterra_scroll_canvas.canvasy(0),old,delta=3)
                        workspace.show('light');root.update()
                        self.assertAlmostEqual(workspace.page._gruterra_scroll_canvas.canvasy(0),light_old,delta=3)
                        workspace.move(1);root.update()
                        self.assertLessEqual(workspace.page._gruterra_scroll_canvas.canvasy(0),1)
                        workspace.move(-1);root.update()
                        self.assertAlmostEqual(workspace.page._gruterra_scroll_canvas.canvasy(0),light_old,delta=3)
                        workspace.show('history');workspace.show('light');root.update()
                        workspace.destroy();root.update()
                        env['synchroniser'].assert_not_called()
        finally:root.destroy()

if __name__=='__main__':unittest.main(defaultTest='ScrollTests')
