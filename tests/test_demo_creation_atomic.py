from contextlib import ExitStack,closing
from pathlib import Path
import sqlite3,sys,tempfile,unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import creer_base_demo as demo

class DemoCreationTests(unittest.TestCase):
    def fixture(self,stack):
        folder=Path(stack.enter_context(tempfile.TemporaryDirectory()))
        path=folder/'demo.db'
        stack.enter_context(patch.object(demo,'DEMO_DIR',folder))
        stack.enter_context(patch.object(demo,'DEMO_DB',path))
        stack.enter_context(patch.object(demo,'charger_schema_depuis_base_locale',side_effect=AssertionError('private schema forbidden')))
        return folder,path

    def test_creation_uses_only_fictional_schema(self):
        with ExitStack() as stack:
            folder,path=self.fixture(stack)
            self.assertEqual(demo.creer_base_demo(),path)
            with closing(sqlite3.connect(path)) as db:
                self.assertEqual(db.execute('SELECT COUNT(*) FROM plantes').fetchone()[0],4)
                self.assertEqual(db.execute('PRAGMA integrity_check').fetchone()[0],'ok')

    def test_existing_demo_is_preserved_by_default(self):
        with ExitStack() as stack:
            folder,path=self.fixture(stack);path.write_bytes(b'existing fictional experiment')
            self.assertEqual(demo.creer_base_demo(),path)
            self.assertEqual(path.read_bytes(),b'existing fictional experiment')

    def test_failure_retains_previous_demo(self):
        with ExitStack() as stack:
            folder,path=self.fixture(stack);path.write_bytes(b'previous fictional experiment')
            stack.enter_context(patch.object(demo,'executer',side_effect=sqlite3.OperationalError('simulated failure')))
            with self.assertRaises(sqlite3.OperationalError):demo.creer_base_demo(force=True)
            self.assertEqual(path.read_bytes(),b'previous fictional experiment')
            self.assertEqual(list(folder.glob('demo-building-*')),[])

    def test_failed_first_creation_leaves_no_partial_database(self):
        with ExitStack() as stack:
            folder,path=self.fixture(stack)
            stack.enter_context(patch.object(demo,'executer',side_effect=sqlite3.OperationalError('simulated failure')))
            with self.assertRaises(sqlite3.OperationalError):demo.creer_base_demo()
            self.assertFalse(path.exists());self.assertEqual(list(folder.glob('demo-building-*')),[])

    def test_database_open_failure_cleans_temporary_file(self):
        with ExitStack() as stack:
            folder,path=self.fixture(stack)
            stack.enter_context(patch.object(demo.sqlite3,'connect',side_effect=sqlite3.OperationalError('unavailable storage')))
            with self.assertRaises(sqlite3.OperationalError):demo.creer_base_demo()
            self.assertFalse(path.exists());self.assertEqual(list(folder.glob('demo-building-*')),[])
