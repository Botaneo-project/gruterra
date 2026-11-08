import ast,sys,tempfile,unittest,json,os
from datetime import datetime
from pathlib import Path
import tkinter as tk

class StartupWindowTests(unittest.TestCase):
    def test_hidden_or_offscreen_window_is_restored_without_database(self):
        path=Path(__file__).resolve().parents[1]/'_app/interface.py'
        node=next(n for n in ast.parse(path.read_text(encoding='utf-8')).body if isinstance(n,ast.FunctionDef) and n.name=='restaurer_fenetre_demarrage')
        with tempfile.TemporaryDirectory() as folder:
            root=tk.Tk()
            try:
                root.geometry('400x300+50000+50000');root.withdraw()
                env={'root':root,'tk':tk,'os':os,'datetime':datetime,'json':json,'DATA_DIR':Path(folder)}
                exec(compile(ast.Module(body=[node],type_ignores=[]),str(path),'exec'),env)
                env['restaurer_fenetre_demarrage']();root.update()
                self.assertEqual(root.state(),'normal');self.assertTrue(root.winfo_viewable())
                self.assertLess(root.winfo_x(),root.winfo_screenwidth())
                self.assertLess(root.winfo_y(),root.winfo_screenheight())
                report=json.loads((Path(folder)/'window-startup-status.json').read_text())
                self.assertTrue(report['viewable']);self.assertEqual(report['pid'],os.getpid())
                self.assertEqual(set(report),{'pid','time','state','viewable','geometry'})
            finally:root.destroy()
