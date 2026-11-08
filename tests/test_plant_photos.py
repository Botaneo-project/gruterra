import sys,sqlite3,tempfile,unittest,hashlib,zipfile,json,os
from pathlib import Path
from unittest.mock import patch
from contextlib import ExitStack
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
from PIL import Image
import database,plant_photos as photos
from sauvegarde_utilisateur import creer_sauvegarde_utilisateur

class PhotoJournalTests(unittest.TestCase):
    def setUp(self):
        self.stack=ExitStack();self.addCleanup(self.stack.close)
        self.root=Path(self.stack.enter_context(tempfile.TemporaryDirectory()));self.db=self.root/'plants.db';self.data=self.root/'data'
        with __import__('contextlib').closing(sqlite3.connect(self.db)) as db:
            db.executescript('CREATE TABLE plantes(id INTEGER PRIMARY KEY,nom TEXT); INSERT INTO plantes VALUES(1,"Fictional Jade"); INSERT INTO plantes VALUES(2,"Fictional Cactus");')
        self.stack.enter_context(patch.object(database,'get_connection',side_effect=lambda:sqlite3.connect(self.db)))
        self.source=self.root/'original.jpg';image=Image.new('RGB',(2400,1200),'green')
        exif=Image.Exif();exif[36867]='2026:09:12 14:30:00';exif[270]='private original metadata';image.save(self.source,exif=exif)
    def add(self,**kwargs):return photos.import_photo(1,self.source,data_dir=self.data,**kwargs)
    def test_open_empty_journal_does_not_create_schema(self):
        self.assertEqual(photos.list_photos(1),[])
        with __import__('contextlib').closing(sqlite3.connect(self.db)) as db:self.assertFalse(db.execute("SELECT 1 FROM sqlite_master WHERE name='plant_photos_v1'").fetchone())
    def test_import_stores_only_metadata_and_leaves_original_unchanged(self):
        before=self.source.read_bytes();result=self.add(observed_date='2026-09-12',caption='Fictional leaves')
        row=photos.list_photos(1)[0]
        self.assertEqual(self.source.read_bytes(),before);self.assertEqual(row['observed_date'],'2026-09-12')
        with Image.open(photos.image_path(row,data_dir=self.data)) as image:
            self.assertLessEqual(max(image.size),2048);self.assertFalse(image.getexif())
        with Image.open(photos.image_path(row,thumbnail=True,data_dir=self.data)) as image:self.assertLessEqual(max(image.size),320)
        with __import__('contextlib').closing(sqlite3.connect(self.db)) as db:self.assertTrue(all(r[2]!='BLOB' for r in db.execute('PRAGMA table_info(plant_photos_v1)')))
    def test_identical_import_is_idempotent_for_same_plant(self):
        a=self.add();b=self.add();self.assertEqual(a['id'],b['id']);self.assertTrue(b['duplicate'])
        self.assertEqual(len(photos.list_photos(1)),1);self.assertEqual(len(list((self.data/'plant_photos').iterdir())),2)
    def test_capture_date_is_only_proposed_and_unknown_is_preserved(self):
        self.assertEqual(photos.inspect_photo(self.source)['date'],'2026-09-12')
        self.add();self.assertIsNone(photos.list_photos(1)[0]['observed_date']);self.assertEqual(photos.list_photos(1)[0]['date_basis'],'unknown')
    def test_edit_is_scoped_to_plant_and_orders_by_capture_date(self):
        result=self.add();photos.edit_photo(1,result['id'],observed_date='2026-08-01',caption='Older capture')
        self.assertEqual(photos.list_photos(1)[0]['observed_date'],'2026-08-01')
        with self.assertRaises(ValueError):photos.edit_photo(2,result['id'],observed_date='2026-10-01')
        self.assertEqual(photos.list_photos(1)[0]['observed_date'],'2026-08-01')
    def test_invalid_date_or_image_does_not_add_a_record(self):
        with self.assertRaises(ValueError):self.add(observed_date='2026-02-30')
        self.source.write_text('not an image')
        with self.assertRaises(Exception):self.add()
        self.assertEqual(photos.list_photos(1),[])
    def test_image_path_rejects_escape(self):
        with self.assertRaises(ValueError):photos.image_path({'image_name':'../../private.jpg'},data_dir=self.data)
    def test_sql_failure_leaves_no_image_or_metadata(self):
        with __import__('contextlib').closing(sqlite3.connect(self.db)) as db:
            photos._schema(db)
            db.execute("CREATE TRIGGER reject_photo BEFORE INSERT ON plant_photos_v1 BEGIN SELECT RAISE(ABORT,'fictional failure'); END")
            db.commit()
        with self.assertRaises(sqlite3.Error):self.add()
        self.assertEqual(photos.list_photos(1),[])
        self.assertFalse(any((self.data/'plant_photos').iterdir()))

    def test_confirmed_ui_import_and_caption_edit_use_local_journal(self):
        import tkinter as tk,time
        from tkinter import ttk,filedialog
        from plant_photo_ui import open_window
        from ui_palette import THEME_CLAIR
        from i18n import utiliser_langue,traduire_courant as t
        def walk(w):
            for child in w.winfo_children():yield child;yield from walk(child)
        root=tk.Tk();root.withdraw()
        try:
            with utiliser_langue('fr'),patch.dict(os.environ,{'BOTANEO_DEMO':'0'}),patch.object(photos,'DATA_DIR',self.data),patch.object(filedialog,'askopenfilenames',return_value=[str(self.source)]):
                window=open_window(root,1,THEME_CLAIR);window.update()
                next(w for w in walk(window) if isinstance(w,tk.Button) and w.cget('text')==t('photo_import')).invoke();window.update()
                dialog=next(w for w in window.winfo_children() if isinstance(w,tk.Toplevel))
                next(w for w in walk(dialog) if isinstance(w,ttk.Button) and w.cget('text')==t('photo_import_confirm')).invoke()
                deadline=time.monotonic()+5
                while time.monotonic()<deadline:
                    window.update()
                    if photos.list_photos(1):break
                    time.sleep(.01)
                self.assertEqual(len(photos.list_photos(1)),1)
                # Let the posted completion callback refresh the table before editing.
                for _ in range(30):window.update();time.sleep(.01)
                button=next(w for w in walk(window) if isinstance(w,tk.Button) and w.cget('text')==t('photo_edit'))
                self.assertEqual(button.cget('state'),'normal');button.invoke();window.update()
                dialog=next(w for w in window.winfo_children() if isinstance(w,tk.Toplevel))
                entries=[w for w in walk(dialog) if isinstance(w,ttk.Entry)];entries[1].insert(0,'Fictional caption')
                next(w for w in walk(dialog) if isinstance(w,ttk.Button) and w.cget('text')==t('save')).invoke();window.update()
                self.assertEqual(photos.list_photos(1)[0]['caption'],'Fictional caption');window.destroy()
        finally:root.destroy()

    def test_backup_includes_derivatives_but_data_export_does_not(self):
        self.add()
        for mode in ('complete','donnees'):
            archive=creer_sauvegarde_utilisateur(self.root,mode,destination=self.root/'backups',db_path=self.db,config_dir=self.root/'config',data_dir=self.data)
            with zipfile.ZipFile(archive) as zipped:
                names=[n for n in zipped.namelist() if '/plant_photos/' in n]
                self.assertEqual(len(names),2 if mode=='complete' else 0)
                manifest=json.loads(zipped.read('MANIFEST_GRUTERRA_BACKUP.json'))
                self.assertEqual(manifest['photos_incluses'],mode=='complete')
                if mode=='complete':self.assertGreater(manifest['photos_octets'],0)

class PhotoDemoUiTests(unittest.TestCase):
    def test_fictional_journal_in_both_languages_and_themes_without_database(self):
        import tkinter as tk
        from tkinter import ttk
        from plant_photo_ui import open_window
        from ui_palette import THEME_CLAIR,THEME_SOMBRE
        from i18n import utiliser_langue
        def walk(w):
            for child in w.winfo_children():yield child;yield from walk(child)
        root=tk.Tk();root.withdraw()
        try:
            with patch.dict(os.environ,{'BOTANEO_DEMO':'1'}),patch.object(photos,'list_photos',side_effect=AssertionError('Real DB access')),patch.object(photos,'import_photo',side_effect=AssertionError('Real import')):
                for language in ('fr','en'):
                    for palette in (THEME_CLAIR,THEME_SOMBRE):
                        with utiliser_langue(language):
                            window=open_window(root,1,palette);window.geometry('600x500');window.update()
                            table=next(w for w in walk(window) if isinstance(w,ttk.Treeview))
                            self.assertEqual(len(table.get_children()),3);self.assertEqual(window.cget('background'),palette['BG']);window.destroy()
        finally:root.destroy()
