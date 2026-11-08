"""Direct interface launch must initialize diagnostics before instance/UI imports."""
import ast
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'_app'))
import support_diagnostic as d


class DirectLaunchTests(unittest.TestCase):
    def test_direct_prefix_creates_journal_and_reentry_keeps_one_session(self):
        source=Path(__file__).resolve().parents[1]/'_app/interface.py'
        tree=ast.parse(source.read_text(encoding='utf-8'));prefix=[]
        for node in tree.body:
            if isinstance(node,ast.ImportFrom) and node.module=='instance_botaneo':break
            prefix.append(node)
        code=compile(ast.Module(body=prefix,type_ignores=[]),str(source),'exec')
        with tempfile.TemporaryDirectory() as temp,patch.dict(os.environ,{'BOTANEO_DATA_DIR':temp,'BOTANEO_DEMO':'0'}),patch.object(d,'_active',None),patch.object(d.atexit,'register'),patch.object(sys,'excepthook'),patch.object(threading,'excepthook'):
            env={};exec(code,env)
            first=d._active
            self.assertIsNotNone(first)
            exec(code,{})
            self.assertIs(first,d._active)
            rows=[json.loads(line) for line in (Path(temp)/'diagnostics/events-0.jsonl').read_text().splitlines()]
            self.assertEqual([r['event'] for r in rows],['startup'])
            self.assertEqual(rows[0]['mode'],'real')


if __name__=='__main__':unittest.main()
