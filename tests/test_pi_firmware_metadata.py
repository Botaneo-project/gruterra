import ast,hashlib,json,tempfile,unittest
from pathlib import Path
from datetime import datetime
source=(Path(__file__).resolve().parents[1]/'raspberry/collector/web_status.py').read_text(encoding='utf-8')
node=next(n for n in ast.parse(source).body if isinstance(n,ast.FunctionDef) and n.name=='sensor_information')
class Metadata(unittest.TestCase):
 def test_cache(self):
  with tempfile.TemporaryDirectory() as d:
   env=dict(BASE=Path(d),hashlib=hashlib,json=json,datetime=datetime)
   exec(compile(ast.Module(body=[node],type_ignores=[]),'test','exec'),env)
   read=env['sensor_information'];self.assertEqual(read('demo'),{})
   p=Path(d)/'releases/20260916/_app/data/capteurs'/(hashlib.sha256(b'DEMO').hexdigest()+'.json');p.parent.mkdir(parents=True)
   p.write_text(json.dumps(dict(schema=1,batterie=0,firmware='3.3.5',versions=[{'version':'3.2.1','observe_le':'2026-10-28T06:00:00Z'},{'version':'3.3.5','observe_le':'2026-10-29T09:00:00Z'},{'version':'bad','observe_le':'bad'}],firmware_lu_le='2026-10-29T09:00:00+00:00')))
   self.assertEqual([v['version'] for v in read('demo')['versions']],['3.2.1','3.3.5']);self.assertEqual(read('demo')['battery'],0);self.assertEqual(read('demo')['firmware'],'3.3.5')
   p.write_text(json.dumps(dict(schema=1,batterie=150,firmware='<script>')));self.assertEqual(read('demo'),{})
   p.write_text('{');self.assertEqual(read('demo'),{})
if __name__=='__main__':unittest.main()
