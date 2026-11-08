import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"raspberry"))
import sqlite3,tempfile,unittest
from pathlib import Path
from contextlib import closing
from cryptography.exceptions import InvalidTag
import archive_secure as a

class ArchiveTests(unittest.TestCase):
 def test_data_and_program_roundtrip(self):
  with tempfile.TemporaryDirectory() as d:
   base=Path(d)/'src';(base/'data').mkdir(parents=True);(base/'collector').mkdir();(base/'config').mkdir()
   for file in ('collector.sqlite3','weather.sqlite3'):
    with closing(sqlite3.connect(base/'data'/file)) as db:db.execute('create table sample(n)');db.execute('insert into sample values(12)');db.commit()
   (base/'collector'/'service.py').write_text('print(42)');(base/'config'/'private.json').write_text('fictional-secret')
   for kind in ('data','program'):
    archive=a.create(base,kind,'fictional-passphrase');self.assertNotIn(b'fictional-secret',archive)
    out=Path(d)/kind;out.mkdir();manifest=a.verify_and_restore(archive,'fictional-passphrase',out);self.assertEqual(manifest['kind'],kind)
    if kind=='data':
     with closing(sqlite3.connect(out/'data'/'collector.sqlite3')) as db:self.assertEqual(db.execute('select n from sample').fetchone()[0],12)
    else:self.assertEqual((out/'config'/'private.json').read_text(),'fictional-secret')
    with self.assertRaises(InvalidTag):a.verify_and_restore(archive,'incorrect-passphrase',Path(d)/'unused')
    changed=archive[:-1]+bytes([archive[-1]^1])
    with self.assertRaises(InvalidTag):a.verify_and_restore(changed,'fictional-passphrase',Path(d)/'unused')
 def test_refuses_short_password_and_missing_data(self):
  with tempfile.TemporaryDirectory() as d:
   with self.assertRaises(ValueError):a.create(d,'program','short')
   with self.assertRaises(ValueError):a.create(d,'data','long-fictional-passphrase')
 def test_will_not_overwrite_existing_destination(self):
  with tempfile.TemporaryDirectory() as d:
   p=Path(d);(p/'collector').mkdir();(p/'config').mkdir();(p/'collector'/'a.py').write_text('x');out=p/'out';out.mkdir();(out/'existing').write_text('unchanged')
   blob=a.create(p,'program','long-fictional-passphrase')
   with self.assertRaises(ValueError):a.verify_and_restore(blob,'long-fictional-passphrase',out)
   self.assertEqual((out/'existing').read_text(),'unchanged')
if __name__=='__main__':unittest.main()
