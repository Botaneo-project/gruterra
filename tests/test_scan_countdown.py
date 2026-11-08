import os,sys,time,threading,unittest,asyncio
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))

class ScanCountdownTests(unittest.TestCase):
    def test_busy_or_refused_addition_keeps_detected_sensor_and_selection(self):
        import tkinter as tk
        from tkinter import ttk
        from sensor_setup_ui import open_window
        from i18n import utiliser_langue,traduire_courant as t
        from ui_palette import THEME_SOMBRE
        def walk(w):
            for child in w.winfo_children():yield child;yield from walk(child)
        candidate={'address':'AA:BB:CC:00:00:01','name':'Flower care fictional','supported':True,'occupied':False}
        async def simulated(*args):return [candidate]
        busy=[False];callback=Mock(return_value=False)
        root=tk.Tk();root.withdraw()
        try:
            with utiliser_langue('fr'),patch.dict(os.environ,{'BOTANEO_DEMO':'0'}),patch('database.get_capteurs',return_value=[]),patch('sensor_discovery.discover_ble',simulated):
                win=open_window(root,THEME_SOMBRE,on_bluetooth=callback,busy=lambda:busy[0])
                buttons=[w for w in walk(win) if isinstance(w,tk.Button)]
                next(w for w in buttons if w.cget('text')==t('setup_scan_pc')).invoke()
                table=next(w for w in walk(win) if isinstance(w,ttk.Treeview))
                for _ in range(20):
                    time.sleep(.02);win.update()
                    if table.get_children():break
                self.assertEqual(len(table.get_children()),1)
                table.selection_set('0')
                choose=next(w for w in buttons if w.cget('text')==t('setup_use'))
                busy[0]=True;choose.invoke();win.update()
                callback.assert_not_called();self.assertTrue(win.winfo_exists())
                busy[0]=False;choose.invoke();win.update()
                self.assertTrue(win.winfo_exists());self.assertEqual(table.selection(),('0',))
                callback.return_value=True;choose.invoke();root.update()
                self.assertFalse(win.winfo_exists());callback.assert_called_with(candidate)
        finally:root.destroy()

    def test_timer_finishing_result_and_error_without_real_radio(self):
        import tkinter as tk
        from sensor_setup_ui import open_window
        from i18n import utiliser_langue,traduire_courant as t
        from ui_palette import THEME_CLAIR,THEME_SOMBRE
        def walk(w):
            for child in w.winfo_children():yield child;yield from walk(child)
        for language,palette,fail in [('fr',THEME_CLAIR,False),('en',THEME_SOMBRE,True)]:
            release=threading.Event()
            async def simulated(*args):
                release.wait(3)
                if fail:raise RuntimeError('fictional failure, never displayed')
                return []
            root=tk.Tk();root.withdraw()
            try:
                with utiliser_langue(language),patch.dict(os.environ,{'BOTANEO_DEMO':'1'}),patch('sensor_discovery.discover_ble',simulated),patch('sensor_setup_ui.time.monotonic',return_value=100) as clock:
                    win=open_window(root,palette,on_bluetooth=lambda *a:self.fail('association'))
                    buttons=[w for w in walk(win) if isinstance(w,tk.Button)]
                    scan=next(w for w in buttons if w.cget('text')==t('setup_scan_pc'))
                    choose=next(w for w in buttons if w.cget('text')==t('setup_use'))
                    def texts():return [str(w.cget('text')) for w in walk(win) if isinstance(w,tk.Label)]
                    scan.invoke();win.update()
                    self.assertEqual(scan.cget('state'),'disabled')
                    self.assertEqual(choose.cget('state'),'disabled')
                    self.assertIn(t('setup_scan_countdown').format(seconds=8),texts())
                    clock.return_value=104;time.sleep(.12);win.update()
                    self.assertIn(t('setup_scan_countdown').format(seconds=4),texts())
                    clock.return_value=109;time.sleep(.12);win.update()
                    self.assertIn(t('setup_scan_finishing'),texts())
                    release.set()
                    for _ in range(20):
                        time.sleep(.02);win.update()
                        if scan.cget('state')=='normal':break
                    self.assertEqual(scan.cget('state'),'normal')
                    self.assertIn(t('setup_scan_failed') if fail else t('setup_scan_done').format(count=0),texts())
                    win.destroy()
            finally:release.set();root.destroy()

if __name__=='__main__':unittest.main()
