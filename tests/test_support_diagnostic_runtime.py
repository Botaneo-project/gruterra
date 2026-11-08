"""Optional integration check of the separately built portable Windows tool."""
import os
from pathlib import Path
import subprocess
import tempfile
import unittest


class PortableDiagnosticTests(unittest.TestCase):
    @unittest.skipUnless(os.environ.get('GRUTERRA_DIAGNOSTIC_EXE'), 'Portable diagnostic executable not selected')
    def test_embedded_runtime_real_and_demo_without_external_python(self):
        executable = Path(os.environ['GRUTERRA_DIAGNOSTIC_EXE']).resolve()
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder); (root / '_app').mkdir(); (root / 'VERSION').write_text('0.1.8-dev')
            env = os.environ.copy()
            env.pop('PYTHONHOME', None); env.pop('PYTHONPATH', None)
            env['PATH'] = str(Path(os.environ['SystemRoot']) / 'System32')
            env['BOTANEO_DATA_DIR'] = str(root / 'data')
            for demo in (False, True):
                result = subprocess.run([str(executable), '--check', '--root', str(root)] + (['--demo'] if demo else []),
                                        env=env, cwd=root, capture_output=True, timeout=30)
                self.assertEqual(result.returncode, 0, 'Embedded diagnostic runtime failed')
            self.assertEqual({p.name for p in root.iterdir()}, {'_app', 'VERSION'})


if __name__ == '__main__': unittest.main()
