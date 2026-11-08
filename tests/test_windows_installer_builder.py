import importlib.util,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[1];sys.path.insert(0,str(ROOT))
import prepare_windows_installer as installer
class InstallerBuildGuardTests(unittest.TestCase):
 def test_database_in_selection_blocks_before_output_or_compilation(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);(root/'_app').mkdir();(root/'_app/plantes.db').write_bytes(b'fictional')
   compiler=root/'compiler.exe';compiler.write_bytes(b'not executed');output=root/'output'
   with patch.object(installer,'ROOT',root),patch.object(installer.release,'RACINE',root),patch.object(installer.release,'lister_fichiers_suivis',return_value=[Path('_app/plantes.db')]),patch.object(installer.subprocess,'run',side_effect=AssertionError('compiler should not run')):
    with self.assertRaises(RuntimeError):installer.build(compiler,output)
   self.assertFalse(output.exists())
 def test_unknown_private_value_blocks_build_selection(self):
  with tempfile.TemporaryDirectory() as directory:
   root=Path(directory);source=root/'public.json';source.write_text('{"access_token":"fictional-filled-value"}')
   with patch.object(installer.release,'RACINE',root),patch.object(installer.guard,'ROOT',root),patch.object(installer.release,'lister_fichiers_suivis',return_value=[Path('public.json')]):
    with self.assertRaisesRegex(RuntimeError,'Public-source validation failed'):installer.checked_files()

class InstallerVersionTests(unittest.TestCase):
 def test_candidate_name_and_compiler_use_actual_version(self):
  with tempfile.TemporaryDirectory() as folder:
   root=Path(folder);(root/'VERSION').write_text('0.1.8-dev',encoding='utf8');compiler=root/'compiler.exe';compiler.touch();out=root/'out'
   script=root/'installer/windows/gruterra_preview.iss';script.parent.mkdir(parents=True);script.write_text('; fictional',encoding='utf8')
   def compile_fake(command,**kwargs):
    name=next(x.split('=',1)[1] for x in command if x.startswith('/DOutputName='));(out/(name+'.exe')).write_bytes(b'fake')
    from types import SimpleNamespace
    return SimpleNamespace(returncode=0,stdout='',stderr='')
   with patch.object(installer,'ROOT',root),patch.object(installer,'checked_files',return_value=[]),patch.object(installer.guard,'problemes_valeurs',return_value=set()),patch.object(installer.subprocess,'run',side_effect=compile_fake) as run:
    exe,_=installer.build(compiler,out)
   self.assertEqual(exe.name,'Gruterra-Setup-0.1.8-dev-candidate.exe')
   self.assertIn('/DBuildVersion=0.1.8-dev',run.call_args.args[0])
