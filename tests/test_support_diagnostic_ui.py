import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import tkinter as tk
import zipfile
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import support_diagnostic as diagnostic
import support_diagnostic_ui as ui


def widgets(root):
    for child in root.winfo_children():
        yield child
        yield from widgets(child)


class DiagnosticUITests(unittest.TestCase):
    def test_preview_themes_languages_small_window_export_cancel(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            with patch.dict(os.environ, {'BOTANEO_DATA_DIR': str(path / 'REAL-DO-NOT-READ')}):
                journal = diagnostic.Journal(diagnostic.directory(path, True), demo=True)
                journal.emit('startup', 'launcher')
                journal.emit('scan_failed', 'bluetooth')
                parent = tk.Tk(); parent.withdraw()
                self.addCleanup(parent.destroy)
                errors = []
                parent.report_callback_exception = lambda *args: errors.append(args[0].__name__)
                for lang in ('fr', 'en'):
                    for dark in (True, False):
                        palette = {'BG': '#101815' if dark else '#f2f6f1', 'TEXT': '#eef6ed' if dark else '#223228', 'CARD': '#1b2821' if dark else '#fbfdf9'}
                        with patch('socket.socket', side_effect=AssertionError('network forbidden')):
                            window = ui.open_window(parent, path, demo=True, language=lang, palette=palette)
                            window.geometry('530x460'); parent.update()
                            text = next(w for w in widgets(window) if isinstance(w, tk.Text))
                            self.assertFalse(text.winfo_ismapped())
                            details=next(w for w in widgets(window) if isinstance(w,tk.Button) and w.cget('text')==ui.TEXT[lang]['details'])
                            details.invoke();parent.update()
                            self.assertTrue(text.winfo_ismapped())
                            self.assertEqual(text.cget('fg'), palette['TEXT'])
                            self.assertEqual(text.cget('bg'), palette['CARD'])
                            preview = json.loads(text.get('1.0', 'end'))
                            self.assertEqual(preview['manifest']['mode'], 'demo')
                            self.assertEqual(preview['manifest']['events'], 2)
                            button = next(w for w in widgets(window) if isinstance(w, tk.Button) and w.cget('text') == ui.TEXT[lang]['save'])
                            with patch.object(ui.filedialog, 'asksaveasfilename', return_value=''), patch.object(ui.diagnostic, 'export_new_bundle') as export:
                                button.invoke(); export.assert_not_called()
                            destination = path / f'{lang}-{dark}.zip'
                            with patch.object(ui.filedialog, 'asksaveasfilename', return_value=str(destination)), patch.object(ui.messagebox, 'showinfo') as info:
                                button.invoke(); info.assert_called_once()
                            with zipfile.ZipFile(destination) as archive:
                                manifest = json.loads(archive.read('manifest.json'))
                            self.assertEqual(manifest, preview['manifest'])
                            self.assertTrue(button.winfo_ismapped())
                            self.assertLess(button.winfo_rooty(), window.winfo_rooty()+window.winfo_height())
                            window.destroy(); parent.update()
                self.assertFalse(errors)


if __name__ == '__main__': unittest.main()
