import unittest,tempfile,uuid,struct,zlib,base64,sqlite3
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/'raspberry'))
import garden_photos as p
from garden_store import connection

def png():
 def chunk(t,b):return struct.pack('>I',len(b))+t+b+struct.pack('>I',zlib.crc32(t+b))
 return b'\x89PNG\r\n\x1a\n'+chunk(b'IHDR',struct.pack('>IIBBBBB',1,1,8,6,0,0,0))+chunk(b'IDAT',zlib.compress(b'\0\xff\0\0\xff'))+chunk(b'IEND',b'')
class Photos(unittest.TestCase):
 def test_roundtrip_retry_backup(self):
  with tempfile.TemporaryDirectory() as d:
   path=Path(d)/'db';plant=str(uuid.uuid4())
   with connection(path) as db,db:db.execute('INSERT INTO garden_plants VALUES (?,?,NULL,1)',(plant,'Jade'))
   request=dict(id=str(uuid.uuid4()),plant_id=plant,image=base64.b64encode(png()).decode())
   p.save(path,request);p.save(path,request)
   self.assertEqual(len(p.listing(path)),1);self.assertEqual(p.read(path,request['id']),png())
   with sqlite3.connect(path) as source,sqlite3.connect(Path(d)/'backup') as target:source.backup(target)
   source.close();target.close()
   self.assertEqual(p.read(Path(d)/'backup',request['id']),png())
   request['plant_id']=str(uuid.uuid4())
   with self.assertRaises(ValueError):p.save(path,request)
 def test_reject_invalid(self):
  for data in (b'<svg/>',png()[:-1],png()+b'payload',b'x'* (p.MAX_BYTES+1)):
   with self.assertRaises(ValueError):p.validate_png(data)
if __name__=='__main__':unittest.main()
