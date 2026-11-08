import ast
import unittest
from pathlib import Path
from unittest.mock import Mock,patch

class WiringTests(unittest.TestCase):
 def test_demo_does_not_request_history(self):
  source=(Path(__file__).resolve().parents[1]/'_app/interface.py').read_text(encoding='utf-8')
  tree=ast.parse(source);f=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='synchroniser_historique_netatmo')
  code=compile(ast.Module(body=[f],type_ignores=[]),'<fixture>','exec')
  import os
  with patch.dict(os.environ,{'BOTANEO_DEMO':'1'}):
   scope={'os':os};exec(code,scope);scope['synchroniser_historique_netatmo'](Mock())
 def test_scheduled_refresh_never_starts_in_demo(self):
  source=(Path(__file__).resolve().parents[1]/'_app/interface.py').read_text(encoding='utf-8')
  tree=ast.parse(source);f=next(x for x in tree.body if isinstance(x,ast.FunctionDef) and x.name=='programmer_historique_netatmo')
  code=compile(ast.Module(body=[f],type_ignores=[]),'<fixture>','exec')
  import os
  refresh=Mock();root=Mock();scope={'os':os,'actualiser_netatmo_seul':refresh,'root':root}
  with patch.dict(os.environ,{'BOTANEO_DEMO':'1'}):exec(code,scope);scope['programmer_historique_netatmo']()
  refresh.assert_not_called();root.after.assert_not_called()
