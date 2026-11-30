import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import zipfile
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / '_app'))
import support_diagnostic as d


class LinkCompatibilityTests(unittest.TestCase):
    def test_older_python_regular_and_missing_paths(self):
        with tempfile.TemporaryDirectory() as folder:
            with patch.object(Path, 'is_junction', None, create=True):
                self.assertFalse(d._linked(Path(folder)))
                self.assertFalse(d._linked(Path(folder) / 'not-created'))

    def test_older_python_reparse_points_are_rejected(self):
        from types import SimpleNamespace
        with patch.object(Path, 'is_junction', None, create=True), \
             patch.object(Path, 'is_symlink', return_value=False), \
             patch.object(Path, 'lstat', return_value=SimpleNamespace(st_file_attributes=1024)):
            self.assertTrue(d._linked(Path('journal')))

    def test_older_python_access_failure_is_not_ignored(self):
        with patch.object(Path, 'is_junction', None, create=True), \
             patch.object(Path, 'is_symlink', return_value=False), \
             patch.object(Path, 'lstat', side_effect=PermissionError):
            with self.assertRaises(PermissionError):
                d._linked(Path('journal'))


class DiagnosticTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.env = patch.dict(os.environ, {'BOTANEO_DATA_DIR': str(self.root / 'data')})
        self.env.start(); self.addCleanup(self.env.stop)
        self.journal = d.Journal(d.directory(self.root))

    def test_closed_vocabulary_and_exception_do_not_leak(self):
        private = 'PRIVATE_TOKEN /Users/person plantname 192.0.2.39 AA:BB:CC:DD:EE:FF'
        self.assertFalse(self.journal.emit(private, 'ui'))
        self.assertTrue(self.journal.emit('scan_done', 'bluetooth', count=2, url=private, body=private, duration_ms=10))
        try:
            raise ValueError(private)
        except ValueError as exc:
            self.journal.exception(type(exc), exc.__traceback__)
        self.assertTrue(self.journal.emit('netatmo_http_error', 'netatmo', http_status=401))
        dest = self.root / 'report.zip'
        d.export(self.root, dest)
        with zipfile.ZipFile(dest) as z:
            self.assertEqual(set(z.namelist()), {'manifest.json', 'events.jsonl'})
            text = ''.join(z.read(n).decode() for n in z.namelist())
        for word in private.split():
            self.assertNotIn(word, text)
        self.assertIn('ValueError', text)
        self.assertIn('401', text)

    def test_tampered_journal_is_projected_and_malformed_rejected(self):
        self.journal.emit('startup', 'launcher')
        file = self.journal.path / 'events-0.jsonl'
        row = json.loads(file.read_text().splitlines()[0])
        row['secret'] = 'do-not-export'
        row['frames'] = [{'module': 'C:/PRIVATE_TOKEN.py', 'line': 1}, {'module': 'interface.py', 'line': 77, 'locals': 'PRIVATE_TOKEN'}]
        row['error'] = ['PRIVATE_TOKEN']
        with file.open('a') as out:
            out.write(json.dumps(row)+'\n')
            out.write(json.dumps(dict(row, event=['invalid']))+'\n')
            out.write('not json\n')
        bundle = d.snapshot(self.root)
        self.assertEqual(len(bundle['events']), 2)
        self.assertNotIn('PRIVATE_TOKEN', json.dumps(bundle))
        self.assertNotIn('do-not-export', json.dumps(bundle))
        self.assertEqual(bundle['manifest']['discarded_records'], 2)

    def test_rotation_quota_and_expiration(self):
        with patch.object(d, 'MAX_BYTES', 700):
            for i in range(80): self.journal.emit('scan_done', 'bluetooth', count=i)
            files = list(self.journal.path.glob('events-*.jsonl'))
            self.assertEqual(len(files), 5)
            self.assertTrue(all(p.stat().st_size <= 700 for p in files))
        for f in files: os.utime(f, (0, 0))
        self.journal.emit('startup', 'launcher')
        self.assertEqual(len(list(self.journal.path.glob('events-*.jsonl'))), 1)

    def test_disk_error_does_not_break_application(self):
        with patch.object(Path, 'mkdir', side_effect=PermissionError('PRIVATE_TOKEN')):
            self.assertFalse(self.journal.emit('startup', 'launcher'))
        self.assertFalse(self.journal.available)
        self.assertTrue(self.journal.emit('startup', 'launcher'))
        self.assertTrue(self.journal.available)

    def test_demo_isolation_and_no_legacy_files(self):
        self.journal.emit('startup', 'launcher')
        demo = d.Journal(d.directory(self.root, True), demo=True)
        demo.emit('scan_failed', 'bluetooth')
        (self.root / 'private_config.json').write_text('PRIVATE_TOKEN')
        self.assertEqual([r['event'] for r in d.snapshot(self.root, demo=True)['events']], ['scan_failed'])
        self.assertEqual([r['event'] for r in d.snapshot(self.root)['events']], ['startup'])

    def test_export_refuses_overwrite_and_removes_partial(self):
        file = self.root / 'existing.zip'; file.write_bytes(b'KEEP')
        with self.assertRaises(RuntimeError): d.export(self.root, file)
        self.assertEqual(file.read_bytes(), b'KEEP')
        target = self.root / 'partial.zip'
        with patch.object(zipfile.ZipFile, 'writestr', side_effect=OSError('PRIVATE_TOKEN')):
            with self.assertRaises(RuntimeError): d.export(self.root, target)
        self.assertFalse(target.exists())

    def test_repeated_export_keeps_old_zip_and_creates_new_dated_copy(self):
        self.journal.emit('startup', 'launcher')
        bundle=d.snapshot(self.root)
        target=self.root/'chosen.zip'
        target.write_bytes(b'KEEP ORIGINAL')
        first=d.export_new_bundle(bundle,target)
        second=d.export_new_bundle(bundle,target)
        self.assertEqual(target.read_bytes(),b'KEEP ORIGINAL')
        self.assertNotEqual(first,second)
        self.assertTrue(first.exists() and second.exists())
        self.assertRegex(d.dated_name(),r'Gruterra-diagnostic-\d{4}-\d{2}-\d{2}_\d{2}-\d{2}-\d{2}\.zip')
        with zipfile.ZipFile(first) as archive:
            self.assertEqual(json.loads(archive.read('manifest.json'))['events'],1)

    def test_preview_export_does_not_include_later_events(self):
        self.journal.emit('startup', 'launcher')
        bundle = d.snapshot(self.root)
        self.journal.emit('scan_done', 'bluetooth')
        target = self.root / 'preview.zip'; d.export_bundle(bundle, target)
        with zipfile.ZipFile(target) as archive:
            lines = archive.read('events.jsonl').decode().splitlines()
        self.assertEqual(len(lines), 1)
        self.assertEqual(json.loads(lines[0])['event'], 'startup')

    def test_oversized_and_invalid_dates_bounded(self):
        self.journal.emit('startup', 'launcher')
        p = self.journal.path / 'events-0.jsonl'
        row = json.loads(p.read_text().splitlines()[0]); row['utc'] = '2199-01-01T00:00:00+00:00'
        with p.open('a') as out:
            out.write(json.dumps(row)+'\n'); out.write('x'*10000+'\n')
        self.assertEqual(len(d.snapshot(self.root)['events']), 1)

    def test_system_thread_and_tk_exception_hooks(self):
        import threading
        from types import SimpleNamespace
        class Root:
            report_callback_exception = staticmethod(lambda *args: None)
        with patch.object(sys, 'excepthook'), patch.object(threading, 'excepthook'), patch.object(d.atexit, 'register'):
            old = d._active
            self.addCleanup(setattr, d, '_active', old)
            d.initialize(self.root)
            root = Root(); d.attach_tk(root)
            try: raise RuntimeError('PRIVATE_TOKEN')
            except RuntimeError as exc:
                sys.excepthook(type(exc), exc, exc.__traceback__)
                root.report_callback_exception(type(exc), exc, exc.__traceback__)
                threading.excepthook(SimpleNamespace(exc_type=type(exc), exc_value=exc, exc_traceback=exc.__traceback__))
            rows = d.snapshot(self.root)['events']
            self.assertEqual({r['component'] for r in rows if r['event']=='exception'}, {'launcher', 'ui', 'thread'})
            self.assertNotIn('PRIVATE_TOKEN', json.dumps(rows))


if __name__ == '__main__': unittest.main()
