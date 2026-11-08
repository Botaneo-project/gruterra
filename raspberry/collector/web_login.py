"""Form authentication for the local dashboard; no stored plaintext password."""
from collections import OrderedDict
import hashlib
import hmac
from html import escape
from http.cookies import SimpleCookie
import secrets
import ssl
import threading
import time
from urllib.parse import parse_qs, urlsplit, urlencode
from web_theme import decorate, preference_cookie

COOKIE='gruterra_session'
CHALLENGE='gruterra_login'


class Sessions:
    def __init__(self, clock=time.monotonic):
        self.clock=clock
        self.lock=threading.RLock()
        self.sessions=OrderedDict()
        self.attempts=OrderedDict()
        self.secret=secrets.token_bytes(32)

    def valid(self, token):
        with self.lock:
            value=self.sessions.get(token)
            now=self.clock()
            if not value:return False
            born,last=value
            if now-born>=8*3600 or now-last>=30*60:
                self.sessions.pop(token,None)
                return False
            self.sessions[token]=(born,now)
            return True

    def issue(self):
        with self.lock:
            now=self.clock()
            self.sessions={k:v for k,v in self.sessions.items() if now-v[0]<8*3600 and now-v[1]<1800}
            self.sessions=OrderedDict(self.sessions)
            while len(self.sessions)>=256:self.sessions.popitem(last=False)
            token=secrets.token_urlsafe(32)
            self.sessions[token]=(now,now)
            return token

    def revoke(self, token):
        with self.lock:self.sessions.pop(token,None)

    def allow_attempt(self, client):
        with self.lock:
            now=self.clock()
            previous=[v for v in self.attempts.pop(client,[]) if now-v<60]
            allowed=len(previous)<8
            if allowed:previous.append(now)
            self.attempts[client]=previous
            while len(self.attempts)>1024:self.attempts.popitem(last=False)
            return allowed

    def challenge(self):
        value=str(int(self.clock()))+':'+secrets.token_urlsafe(24)
        return value+':'+hmac.new(self.secret,value.encode(),'sha256').hexdigest()

    def check_challenge(self, cookie, posted):
        if not cookie or not hmac.compare_digest(cookie.encode(),posted.encode()):return False
        try:
            stamp,nonce,signature=posted.split(':')
            expected=hmac.new(self.secret,(stamp+':'+nonce).encode(),'sha256').hexdigest()
            age=self.clock()-int(stamp)
            return 0<=age<=300 and hmac.compare_digest(signature,expected)
        except (ValueError,TypeError):return False


def cookie_value(headers, name):
    try:
        cookie=SimpleCookie();cookie.load(headers.get('Cookie',''))
        return cookie[name].value if name in cookie else ''
    except Exception:return ''


def cookie_header(name,value,secure=False,clear=False):
    return name+'='+value+'; Path=/; HttpOnly; SameSite=Strict'+('; Secure' if secure else '')+('; Max-Age=0' if clear else '')


def safe_next(value):
    return value if value in ('/','/garden','/weather') else '/'


def login_page(lang,nonce,next_path='/',error=''):
    en=lang=='en'
    title='Sign in' if en else 'Connexion'
    username='Username' if en else 'Identifiant'
    password='Password' if en else 'Mot de passe'
    button='Sign in' if en else 'Se connecter'
    intro='Your Raspberry dashboard. Use your existing credentials.' if en else 'Votre tableau de bord Raspberry. Utilisez vos identifiants habituels.'
    note='Session expires after 30 minutes of inactivity. No plaintext password is saved on the Raspberry.' if en else 'La session expire après 30 minutes d’inactivité. Aucun mot de passe en clair n’est enregistré sur le Raspberry.'
    return f'''<!doctype html><html lang="{lang}"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Gruterra · {title}</title>
<style>:root{{color-scheme:light dark;--bg:#e4eae1;--card:#f0f3eb;--text:#223228;--muted:#526458;--line:#a7b8aa;--accent:#356644;--field:#fff;--error:#93312f}}@media(prefers-color-scheme:dark){{:root{{--bg:#111816;--card:#1b2521;--text:#e8f0ea;--muted:#b1c1b7;--line:#658071;--accent:#82c990;--field:#111816;--error:#ffa8a5}}}}*{{box-sizing:border-box}}body{{margin:0;background:var(--bg);color:var(--text);font:16px/1.5 system-ui,sans-serif;min-height:100vh;display:grid;place-items:center;padding:24px}}main{{width:100%;max-width:430px;padding:28px;border:1px solid var(--line);border-radius:18px;background:var(--card)}}h1{{margin:0 0 8px;font-size:28px}}p{{color:var(--muted)}}label{{display:block;font-weight:600;margin:18px 0 6px}}input{{width:100%;font:inherit;padding:12px;border:1px solid var(--line);border-radius:8px;background:var(--field);color:var(--text)}}button{{width:100%;margin-top:24px;padding:13px;font:inherit;font-weight:700;background:var(--accent);color:var(--bg);border:0;border-radius:8px;cursor:pointer}}:focus-visible{{outline:3px solid var(--accent);outline-offset:3px}}.error{{color:var(--error);font-weight:600}}small{{display:block;margin-top:20px;color:var(--muted)}}a{{color:var(--accent)}}</style>
<main><h1>Gruterra</h1><p>{intro}</p><h2>{title}</h2>
{('<p class="error" role="alert">'+escape(error)+'</p>') if error else ''}
<form method="post" action="/login" autocomplete="on">
<input type="hidden" name="csrf" value="{escape(nonce,quote=True)}"><input type="hidden" name="next" value="{escape(safe_next(next_path),quote=True)}">
<label for="username">{username}</label><input id="username" name="username" type="text" autocomplete="username" autocapitalize="none" spellcheck="false" maxlength="256" required>
<label for="password">{password}</label><input id="password" name="password" type="password" autocomplete="current-password" maxlength="1024" required>
<button type="submit">{button}</button></form><small>{note}</small>
<p><a href="/login?lang={'fr' if en else 'en'}">{'Français' if en else 'English'}</a></p></main></html>'''


def logout_form(csrf,lang):
    label='Sign out' if lang=='en' else 'Se déconnecter'
    return '<form method="post" action="/logout" style="text-align:right"><input type="hidden" name="csrf" value="'+escape(csrf,quote=True)+'"><button type="submit" style="width:auto;margin:0;padding:8px 12px">'+label+'</button></form>'


class LoginHandlerMixin:
    def secure_cookie(self):
        return isinstance(self.connection,ssl.SSLSocket)

    def send_login_response(self,status,body=b'',headers=()):
        if body.startswith(b'<!doctype html>'):
            page=body.decode('utf-8')
            lang='en' if '<html lang="en">' in page else 'fr'
            body=decorate(page,self.path,self.headers.get('Cookie',''),lang).encode()
            headers=list(headers)+[('Set-Cookie',preference_cookie(self.path,self.headers.get('Cookie',''),self.secure_cookie()))]
        self.send_response(status)
        for name,value in headers:self.send_header(name,value)
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Type','text/html; charset=utf-8')
        self.send_header('Content-Length',str(len(body)))
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('X-Frame-Options','DENY')
        self.send_header('Referrer-Policy','no-referrer')
        self.send_header('Content-Security-Policy',"default-src 'none'; script-src 'self'; style-src 'unsafe-inline'; form-action 'self'; frame-ancestors 'none'; base-uri 'none'")
        self.end_headers()
        if body:self.wfile.write(body)

    def authenticated(self):
        allowed=self.server.sessions.valid(cookie_value(self.headers,COOKIE))
        if not allowed:
            route=urlsplit(self.path).path
            if route.startswith('/api/') or self.command!='GET':
                self.send_login_response(401)
            else:
                self.send_login_response(303,headers=[('Location','/login?'+urlencode({'next':safe_next(route)}))])
        return allowed

    def login_get(self,lang):
        if urlsplit(self.path).path!='/login':return False
        nonce=self.server.sessions.challenge()
        query=parse_qs(urlsplit(self.path).query)
        next_path=safe_next(query.get('next',['/'])[0])
        self.send_login_response(200,login_page(lang,nonce,next_path).encode(),[(
            'Set-Cookie',cookie_header(CHALLENGE,nonce,self.secure_cookie())),('Set-Cookie','gruterra_lang='+lang+'; Path=/; HttpOnly; SameSite=Lax')])
        return True

    def login_post(self,lang):
        route=urlsplit(self.path).path
        if route not in ('/login','/logout'):return False
        if self.headers.get('Transfer-Encoding'):
            self.send_login_response(400);return True
        try:
            size=int(self.headers.get('Content-Length','0'))
            if not 0<size<=4096:
                self.send_login_response(413);return True
            if self.headers.get_content_type()!='application/x-www-form-urlencoded':
                self.send_login_response(400);return True
            form=parse_qs(self.rfile.read(size).decode('utf-8'),max_num_fields=5)
            if any(len(value)!=1 for value in form.values()):raise ValueError()
        except (ValueError,UnicodeError):
            self.send_login_response(400);return True
        if route=='/logout':
            if not self.authenticated():return True
            if not hmac.compare_digest(form.get('csrf',[''])[0].encode(),self.server.csrf.encode()):
                self.send_login_response(403);return True
            self.server.sessions.revoke(cookie_value(self.headers,COOKIE))
            self.send_login_response(303,headers=[('Location','/login'),('Set-Cookie',cookie_header(COOKIE,'',self.secure_cookie(),True))])
            return True
        if not self.server.sessions.check_challenge(cookie_value(self.headers,CHALLENGE),form.get('csrf',[''])[0]):
            self.send_login_response(403);return True
        if not self.server.sessions.allow_attempt(self.client_address[0]):
            self.send_login_response(429,headers=[('Retry-After','60')]);return True
        user=form.get('username',[''])[0];password=form.get('password',[''])[0]
        config=self.server.auth
        bounded=len(user)<=256 and len(password)<=1024
        hashed=hashlib.pbkdf2_hmac('sha256',password.encode(),bytes.fromhex(config['salt']),200000).hex() if bounded else ''
        if not bounded or not hmac.compare_digest(user.encode(),config['user'].encode()) or not hmac.compare_digest(hashed,config['hash']):
            nonce=self.server.sessions.challenge()
            error='Incorrect username or password.' if lang=='en' else 'Identifiant ou mot de passe incorrect.'
            self.send_login_response(401,login_page(lang,nonce,form.get('next',['/'])[0],error).encode(),[('Set-Cookie',cookie_header(CHALLENGE,nonce,self.secure_cookie()))])
            return True
        self.server.sessions.revoke(cookie_value(self.headers,COOKIE))
        token=self.server.sessions.issue()
        self.send_login_response(303,headers=[('Location',safe_next(form.get('next',['/'])[0])),
            ('Set-Cookie',cookie_header(COOKIE,token,self.secure_cookie())),
            ('Set-Cookie',cookie_header(CHALLENGE,'',self.secure_cookie(),True))])
        return True
