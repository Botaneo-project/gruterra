import importlib.util
from pathlib import Path
import unittest

ROOT=Path(__file__).resolve().parents[1]
spec=importlib.util.spec_from_file_location('install_path',ROOT/'installer/check_install_path.py')
module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)


class InstallationPathTests(unittest.TestCase):
    def test_short_paths_and_spaces_are_allowed(self):
        self.assertTrue(module.installation_path_supported('C:/Users/Example/Gruterra test'))

    def test_conservative_boundary_is_explicit(self):
        self.assertTrue(module.installation_path_supported('a'*120))
        self.assertFalse(module.installation_path_supported('a'*121))

    def test_windows_utf16_units_are_counted(self):
        self.assertEqual(module.path_units('\U0001f331'),2)
        self.assertFalse(module.installation_path_supported('\U0001f331'*61))

    def test_installer_checks_before_venv_creation(self):
        text=(ROOT/'Installer_Gruterra.bat').read_text(encoding='utf-8')
        self.assertLess(text.index('installer\\check_install_path.py'),text.index('-m venv .venv'))

    def test_release_refuses_missing_path_helper(self):
        import sys,tempfile
        from unittest.mock import patch
        sys.path.insert(0,str(ROOT))
        import prepare_release
        with tempfile.TemporaryDirectory() as folder:
            root=Path(folder)
            (root/'Installer_Gruterra.bat').write_text('python installer\\check_install_path.py')
            with patch.object(prepare_release,'RACINE',root):
                with self.assertRaises(RuntimeError):
                    prepare_release.verifier_liste_archive([Path('Installer_Gruterra.bat')])


if __name__=='__main__':unittest.main()
