import hashlib,json,sqlite3,tempfile,threading,unittest,urllib.request,urllib.error,uuid, http.cookiejar, re
from urllib.parse import urlencode
from pathlib import Path
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import sys
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'raspberry/collector'),str(ROOT/'raspberry'),str(ROOT/'_app')]
import web_status as web
class HTTPTests(unittest.TestCase):
 def test_auth_csrf_and_idempotent_save(self):
  with tempfile.TemporaryDirectory() as d:
   base=Path(d);(base/'data').mkdir();db=sqlite3.connect(base/'data/collector.sqlite3');db.execute('CREATE TABLE sensor_status(sensor_id TEXT)');db.close()
   server=ThreadingHTTPServer(('127.0.0.1',0),web.Handler);server.csrf='test-csrf';server.sessions=web.Sessions();server.request_lock=threading.Lock();salt=b'0'*16
   server.auth={'user':'demo','salt':salt.hex(),'hash':hashlib.pbkdf2_hmac('sha256',b'demo',salt,200000).hex()}
   thread=threading.Thread(target=server.serve_forever,daemon=True)
   with patch.object(web,'BASE',base):
    thread.start()
    try:
     opener=urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
     def request(path,body=None,auth=True,token=True):
      headers={}
      if token:headers['X-Botaneo-Token']='test-csrf'
      req=urllib.request.Request('http://127.0.0.1:'+str(server.server_port)+path,headers=headers,data=json.dumps(body).encode() if body is not None else None)
      try:
       with opener.open(req) as r:return r.status,r.read().decode()
      except urllib.error.HTTPError as e:return e.code,e.read().decode()
     self.assertEqual(request('/api/garden',auth=False)[0],401)
     login=opener.open('http://127.0.0.1:'+str(server.server_port)+'/login').read().decode()
     csrf=re.search(r'name="csrf" value="([^"]+)"',login).group(1)
     opener.open('http://127.0.0.1:'+str(server.server_port)+'/login', urlencode({'username':'demo','password':'demo','csrf':csrf,'next':'/garden'}).encode()).read()
     body={'action':'plant_create','event_id':str(uuid.uuid4()),'name':'Demo','sensor':''}
     self.assertEqual(request('/api/garden',body,token=False)[0],403)
     self.assertEqual(request('/api/garden',body)[0],204);self.assertEqual(request('/api/garden',body)[0],204)
     self.assertEqual(len(json.loads(request('/api/garden')[1])['plants']),1)
     self.assertIn('Plants and care',request('/garden?lang=en')[1]);self.assertIn('Plantes et soins',request('/garden?lang=fr')[1])
    finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':unittest.main()
