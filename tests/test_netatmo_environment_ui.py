import unittest
from unittest.mock import patch
import tkinter as tk
from tkinter import ttk
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from i18n import utiliser_langue, traduire_courant as t
from ui_palette import history_palette
import netatmo_environment_ui as ui


def descendants(widget):
    for child in widget.winfo_children():
        yield child
        yield from descendants(child)


class EnvironmentalViewTests(unittest.TestCase):
    def test_demo_is_local_bilingual_and_visible_in_both_themes(self):
        root=tk.Tk();root.withdraw()
        try:
            for language in ('fr','en'):
                for dark in (False,True):
                    with self.subTest(language=language,dark=dark),utiliser_langue(language),patch.object(ui,'DEMO_MODE',True),patch.object(ui.env,'link') as real_write:
                        frame=tk.Frame(root);frame.pack()
                        try:
                            ui.open_panel(frame,1,'Fictional',history_palette(dark));root.update()
                            button=next(w for w in descendants(frame) if isinstance(w,tk.Button))
                            self.assertEqual(button.cget('text'),t('environment_link'))
                            button.invoke();root.update();real_write.assert_not_called()
                            self.assertTrue(any('2026-10-20' in w.cget('text') for w in descendants(frame) if isinstance(w,tk.Label)))
                            boxes=[w for w in descendants(frame) if isinstance(w,ttk.Combobox)]
                            self.assertEqual(len(boxes),2)
                            boxes[1].current(2);boxes[1].event_generate('<<ComboboxSelected>>');root.update()
                            self.assertTrue(any('2026-10-20' in w.cget('text') for w in descendants(frame) if isinstance(w,tk.Label)))
                            compare=next(w for w in descendants(frame) if isinstance(w,tk.Button) and w.cget('text')==t('environment_cycle_button'))
                            compare.invoke();root.update()
                            self.assertTrue(any('70 ml' in w.cget('text') for w in descendants(frame) if isinstance(w,tk.Label)))
                            real_write.assert_not_called()
                            remove=next(w for w in descendants(frame) if isinstance(w,tk.Button) and w.cget('text')==t('environment_unlink'))
                            remove.invoke();root.update()
                            self.assertFalse(any('2026-10-20' in w.cget('text') for w in descendants(frame) if isinstance(w,tk.Label)))
                        finally:frame.destroy()
        finally:root.destroy()
