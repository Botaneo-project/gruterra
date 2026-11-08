"""Draft state and close decisions with fake configuration and mocked persistence."""
import os
from pathlib import Path
import sys
import tkinter as tk
from tkinter import ttk
import unittest
from unittest.mock import Mock,patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import home_assistant_ui as ui
import ui_draft_guard as guard
from ui_palette import THEME_CLAIR,THEME_SOMBRE
from i18n import utiliser_langue,traduire_courant as t


def widgets(parent):
    for child in parent.winfo_children():
        yield child;yield from widgets(child)


class DraftGuardTests(unittest.TestCase):
    def setUp(self):
        self.root=tk.Tk();self.root.withdraw();self.addCleanup(self.root.destroy)
        self.errors=[];self.root.report_callback_exception=lambda *args:self.errors.append(args[0].__name__)
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ,{'BOTANEO_DEMO':'0'}))
        self.stack.enter_context(patch('socket.socket',side_effect=AssertionError('No network')))
        row={'entity_id':'sensor.demo_soil','device_id':'fictional','model':'fictional','hardware_id':'zigbee:0011223344556677','hardware_confirmed':True,'plant_id':None,'metric':'soil_moisture','test_data':True}
        self.stack.enter_context(patch.object(ui,'load',return_value={'schema_version':1,'entities':[row],'base_url':'','instance_id':'draft','sync_on_request':False}))
        self.stack.enter_context(patch.object(ui,'assess_mappings',side_effect=lambda rows:['ready']*len(rows)))
        self.stack.enter_context(patch('home_assistant_view.plants',return_value=[]))
        self.save=self.stack.enter_context(patch.object(ui,'save_config',return_value={}))

    def open(self,palette=THEME_CLAIR):
        window=ui.open_window(self.root,palette);window.update();return window

    def button(self,window,key):
        return next(w for w in widgets(window) if isinstance(w,tk.Button) and w.cget('text')==t(key))

    def change_url(self,window):
        entry=next(w for w in widgets(window) if isinstance(w,tk.Entry) and not isinstance(w,ttk.Combobox) and not w.cget('show'))
        entry.insert(0,'https://example.invalid');window.update()

    def test_clean_close_no_prompt_and_stay_discard_never_save(self):
        window=self.open()
        with patch.object(guard,'ask_unsaved') as prompt:
            self.assertTrue(window.request_close());prompt.assert_not_called()
        for choice in ('stay','discard'):
            window=self.open();self.change_url(window);self.assertTrue(window.has_unsaved())
            with patch.object(guard,'ask_unsaved',return_value=choice):result=window.request_close()
            self.assertEqual(result,choice=='discard')
            if choice=='stay':self.assertTrue(window.winfo_exists());window.destroy()
        self.save.assert_not_called();self.assertFalse(self.errors)

    def test_save_failure_keeps_draft_then_success_closes_once(self):
        window=self.open();self.change_url(window)
        with patch.object(guard,'ask_unsaved',return_value='save'):
            self.save.side_effect=ValueError('invalid_url')
            self.assertFalse(window.request_close())
            self.assertTrue(window.winfo_exists());self.assertTrue(window.has_unsaved())
            self.save.side_effect=None
            self.assertTrue(window.request_close())
        self.assertEqual(self.save.call_count,2);self.assertFalse(self.errors)

    def test_remove_undo_and_explicit_save_keep_history_outside_this_action(self):
        window=self.open();table=next(w for w in widgets(window) if isinstance(w,ttk.Treeview))
        before=table.item(table.get_children()[0],'values');table.selection_set('0')
        self.button(window,'ha_remove').invoke();window.update()
        self.assertEqual(len(table.get_children()),0);self.assertTrue(window.has_unsaved())
        undo=self.button(window,'ha_draft_undo');self.assertEqual(str(undo.cget('state')),'normal')
        undo.invoke();window.update()
        self.assertEqual(table.item(table.get_children()[0],'values'),before)
        self.assertFalse(window.has_unsaved());self.save.assert_not_called()
        table.selection_set('0');self.button(window,'ha_remove').invoke()
        self.button(window,'ha_save').invoke();window.update()
        self.save.assert_called_once();self.assertFalse(window.has_unsaved())
        self.assertEqual(str(undo.cget('state')),'disabled');window.destroy()
        self.assertFalse(self.errors)

    def test_editor_close_keeps_parent_draft_until_explicit_accept(self):
        window=self.open();table=next(w for w in widgets(window) if isinstance(w,ttk.Treeview));table.selection_set('0')
        self.button(window,'ha_edit').invoke();window.update()
        editor=next(w for w in window.winfo_children() if isinstance(w,tk.Toplevel))
        field=next(w for w in widgets(editor) if isinstance(w,tk.Entry) and not isinstance(w,ttk.Combobox))
        field.delete(0,'end');field.insert(0,'sensor.demo_changed')
        with patch.object(guard,'ask_unsaved',return_value='stay'):
            self.assertFalse(editor.request_close());self.assertFalse(window.has_unsaved())
        with patch.object(guard,'ask_unsaved',return_value='save'):
            self.assertTrue(editor.request_close())
        self.assertTrue(window.has_unsaved());self.save.assert_not_called();window.destroy()
        self.assertFalse(self.errors)

    def test_prompt_readable_with_three_actions_both_themes_and_languages(self):
        for language in ('fr','en'):
            for palette in (THEME_CLAIR,THEME_SOMBRE):
                with utiliser_langue(language):
                    parent=tk.Toplevel(self.root);parent.geometry('620x440');parent.update()
                    def choose():
                        dialog=next(w for w in parent.winfo_children() if isinstance(w,tk.Toplevel))
                        buttons=[w for w in widgets(dialog) if isinstance(w,tk.Button)]
                        self.assertEqual({w.cget('text') for w in buttons},{t('save'),t('draft_discard'),t('draft_stay')})
                        self.assertTrue(all(w.winfo_ismapped() for w in buttons))
                        next(w for w in buttons if w.cget('text')==t('draft_stay')).invoke()
                    parent.after(60,choose)
                    self.assertEqual(guard.ask_unsaved(parent,palette),'stay')
                    parent.destroy();self.root.update()
        self.save.assert_not_called();self.assertFalse(self.errors)

    def test_demo_simulates_choices_without_writing_configuration(self):
        with patch.dict(os.environ,{'BOTANEO_DEMO':'1'}):
            window=self.open()
            with patch.object(guard,'ask_unsaved',return_value='save'):
                self.button(window,'ha_draft_demo').invoke();window.update()
            self.assertFalse(window.has_unsaved())
            self.save.assert_not_called();window.destroy()
        self.assertFalse(self.errors)

    def test_parent_close_cannot_silently_destroy_an_edited_child(self):
        window=self.open();table=next(w for w in widgets(window) if isinstance(w,ttk.Treeview));table.selection_set('0')
        self.button(window,'ha_edit').invoke();window.update()
        editor=next(w for w in window.winfo_children() if isinstance(w,tk.Toplevel))
        field=next(w for w in widgets(editor) if isinstance(w,tk.Entry) and not isinstance(w,ttk.Combobox))
        field.insert('end','_changed')
        with patch.object(guard,'ask_unsaved',return_value='stay') as prompt:
            self.assertFalse(window.request_close());prompt.assert_called_once()
        self.assertTrue(editor.winfo_exists());self.assertTrue(window.winfo_exists())
        with patch.object(guard,'ask_unsaved',return_value='discard') as prompt:
            self.assertTrue(window.request_close());prompt.assert_called_once()
        self.save.assert_not_called();self.assertFalse(self.errors)


if __name__=='__main__':unittest.main()
