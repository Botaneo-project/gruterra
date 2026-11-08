import hashlib
from html.parser import HTMLParser
import http.client
from http.cookies import SimpleCookie
import importlib.util
from pathlib import Path
import re
import sys
import threading
import unittest
from urllib.parse import urlencode
ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/'raspberry/collector'),str(ROOT/'raspberry'),str(ROOT/'_app')]
from web_login import Sessions,cookie_header,login_page
spec=importlib.util.spec_from_file_location('reviewed_web_status',Path(__file__).resolve().parents[1]/'raspberry/collector/web_status.py')
web=importlib.util.module_from_spec(spec);spec.loader.exec_module(web)


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.time=1000
        self.sessions=Sessions(lambda:self.time)

    def test_idle_expiry(self):
        token=self.sessions.issue();self.time+=1800
        self.assertFalse(self.sessions.valid(token))

    def test_absolute_expiry_despite_activity(self):
        token=self.sessions.issue()
        for _ in range(28):
            self.time+=1000;self.assertTrue(self.sessions.valid(token))
        self.time+=1000;self.assertFalse(self.sessions.valid(token))

    def test_random_tokens_and_revocation(self):
        first=self.sessions.issue();second=self.sessions.issue()
        self.assertNotEqual(first,second)
        self.sessions.revoke(first)
        self.assertFalse(self.sessions.valid(first));self.assertTrue(self.sessions.valid(second))

    def test_throttling_and_recovery(self):
        self.assertTrue(all(self.sessions.allow_attempt('local') for _ in range(8)))
        self.assertFalse(self.sessions.allow_attempt('local'))
        self.time+=61;self.assertTrue(self.sessions.allow_attempt('local'))

    def test_challenge_signed_and_expiring(self):
        value=self.sessions.challenge()
        self.assertTrue(self.sessions.check_challenge(value,value))
        self.assertFalse(self.sessions.check_challenge(value,value+'a'))
        self.assertFalse(self.sessions.check_challenge(value,'é'))
        self.time+=301;self.assertFalse(self.sessions.check_challenge(value,value))

    def test_secure_cookie_only_for_tls(self):
        self.assertIn('; Secure',cookie_header('a','b',True))
        self.assertNotIn('; Secure',cookie_header('a','b',False))
        self.assertIn('HttpOnly; SameSite=Strict',cookie_header('a','b'))


class HttpTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server=web.ThreadingHTTPServer(('127.0.0.1',0),web.Handler)
        cls.server.auth={'user':'fictional-user','salt':'00'*16,'hash':hashlib.pbkdf2_hmac('sha256',b'fictional-password',bytes(16),200000).hex()}
        cls.server.csrf='fictional-csrf'
        cls.server.request_lock=threading.Lock()
        cls.thread=threading.Thread(target=cls.server.serve_forever,daemon=True);cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.server.shutdown();cls.server.server_close();cls.thread.join(5)

    def setUp(self):
        self.server.sessions=Sessions()
        self.cookies={}

    def request(self,path,method='GET',form=None,body=None,headers=None):
        head={'Cookie':'; '.join(k+'='+v for k,v in self.cookies.items())}
        if form is not None:
            body=urlencode(form);head['Content-Type']='application/x-www-form-urlencoded'
        head.update(headers or {})
        con=http.client.HTTPConnection('127.0.0.1',self.server.server_port,timeout=5)
        try:
            con.request(method,path,body=body,headers=head)
            response=con.getresponse();data=response.read().decode('utf-8')
            result=(response.status,dict(response.getheaders()),data)
            for name,value in response.getheaders():
                if name.lower()=='set-cookie':
                    cookie=SimpleCookie();cookie.load(value)
                    for key,item in cookie.items():
                        if item['max-age']=='0':self.cookies.pop(key,None)
                        else:self.cookies[key]=item.value
            return result
        finally:con.close()

    def nonce(self,path='/login'):
        status,headers,body=self.request(path)
        self.assertEqual(status,200)
        return re.search('name="csrf" value="([^"]+)"',body).group(1)

    def login(self,**overrides):
        form={'username':'fictional-user','password':'fictional-password','csrf':self.nonce(),'next':'/'}
        form.update(overrides)
        return self.request('/login','POST',form)

    def test_protected_pages_redirect_without_popup(self):
        for path in ('/','/garden','/weather'):
            status,headers,_=self.request(path)
            self.assertEqual(status,303);self.assertNotIn('WWW-Authenticate',headers)
            self.assertTrue(headers['Location'].startswith('/login?'))

    def test_apis_reject_unauthenticated_requests(self):
        for path in ('/api/status','/api/weather','/api/garden','/api/collect'):
            status,headers,_=self.request(path)
            self.assertEqual(status,401);self.assertNotIn('WWW-Authenticate',headers)

    def test_autofill_accessible_fields_and_languages(self):
        for lang in ('fr','en'):
            _,_,body=self.request('/login?lang='+lang)
            self.assertIn('autocomplete="username"',body)
            self.assertIn('autocomplete="current-password"',body)
            self.assertIn('type="password"',body)
            self.assertIn('<label for="username">',body)
            self.assertRegex(body,r'<html[^>]+lang="'+lang+'"')

    def test_good_login_and_logout(self):
        status,headers,_=self.login()
        self.assertEqual(status,303)
        self.assertIn('gruterra_session',self.cookies)
        token=self.cookies['gruterra_session']
        status,_,body=self.request('/')
        self.assertEqual(status,200);self.assertIn('/logout',body)
        self.assertNotIn('fictional-password',body)
        self.assertEqual(self.request('/logout','POST',{'csrf':'fictional-csrf'})[0],303)
        self.assertFalse(self.server.sessions.valid(token))
        self.assertNotIn('gruterra_session',self.cookies)
        self.assertEqual(self.request('/')[0],303)

    def test_bad_credentials_no_session(self):
        status,headers,body=self.login(password='incorrect')
        self.assertEqual(status,401)
        self.assertNotIn('gruterra_session',self.cookies)
        self.assertIn('Identifiant ou mot de passe incorrect',body)

    def test_bad_login_csrf(self):
        self.assertEqual(self.login(csrf='incorrect')[0],403)

    def test_logout_requires_csrf(self):
        self.login();token=self.cookies['gruterra_session']
        self.assertEqual(self.request('/logout','POST',{'csrf':'é'})[0],403)
        self.assertTrue(self.server.sessions.valid(token))

    def test_session_rotated_on_login(self):
        self.login();first=self.cookies['gruterra_session']
        self.login();self.assertNotEqual(first,self.cookies['gruterra_session'])
        self.assertFalse(self.server.sessions.valid(first))

    def test_open_redirect_blocked(self):
        status,headers,_=self.login(next='https://example.invalid/')
        self.assertEqual(status,303);self.assertEqual(headers['Location'],'/')

    def test_oversized_request_and_wrong_content_type(self):
        self.assertEqual(self.request('/login','POST',body='a'*4097)[0],413)
        self.assertEqual(self.request('/login','POST',body='a=1')[0],400)

    def test_request_rate_limit(self):
        for _ in range(8):self.assertEqual(self.login(password='wrong')[0],401)
        status,headers,_=self.login(password='wrong')
        self.assertEqual(status,429);self.assertEqual(headers['Retry-After'],'60')

    def test_no_credential_in_get_response_or_headers(self):
        _,headers,body=self.request('/login')
        self.assertNotIn('fictional-password',body+str(headers))
        self.assertIn("form-action 'self'",headers['Content-Security-Policy'])
        self.assertEqual(headers['Cache-Control'],'no-store')


if __name__=='__main__':unittest.main()
