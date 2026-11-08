"""Shared explicit theme for all dashboard pages, independent of browser defaults."""
from html import escape
from http.cookies import SimpleCookie
from urllib.parse import parse_qs,urlsplit,urlencode

CSS='''<style id="gruterra-theme">
:root[data-theme="light"]{color-scheme:light;--bg:#e4eae1;--card:#f0f3eb;--text:#223228;--muted:#526458;--border:#bacabc;--field:#fafcf8;--accent:#356644;--button-fg:#ffffff;--soft:#dbe7da;--warning:#8d571a;--warning-bg:#f0e7d6;--blue:#315e83;--bar:#247aa4;--grid:#a7b8aa;--error:#93312f;--line:#bacabc}
:root[data-theme="dark"]{color-scheme:dark;--bg:#111816;--card:#1b2521;--text:#e8f0ea;--muted:#b1c1b7;--border:#52695b;--field:#111816;--accent:#82c990;--button-fg:#111816;--soft:#203b2a;--warning:#f0b35d;--warning-bg:#3b2c1c;--blue:#8dbaf0;--bar:#65c7ff;--grid:#52695b;--error:#ffa8a5;--line:#52695b}
body{background:var(--bg);color:var(--text)}input,select,textarea{background:var(--field);color:var(--text);border-color:var(--border)}button{background:var(--accent);color:var(--button-fg)}button:disabled{background:var(--soft);color:var(--muted)}a{color:var(--accent)}
.theme-switch{display:flex;align-items:center;flex-wrap:wrap;gap:8px;font-size:14px;margin:0 0 18px}.theme-switch a{display:inline-block;padding:8px 12px;border:1px solid var(--border);border-radius:8px;text-decoration:none;min-height:38px}.theme-switch a[aria-current="true"]{background:var(--soft);font-weight:700;border-color:var(--accent)}.theme-switch a:focus-visible{outline:3px solid var(--accent);outline-offset:3px}
</style>'''

# Trusted source templates only. SVG presentation attributes support CSS variables,
# including the graph elements created after automatic refresh.
COLORS={
 '#eff4ef':'--bg','#f2f6f1':'--bg','#223228':'--text',
 '#58665a':'--muted','#536459':'--muted','#435447':'--muted',
 '#24583b':'--accent','#326b47':'--accent',
 '#dde7dc':'--border','#ccdccc':'--border','#b7cdbb':'--border',
 '#dce5dc':'--grid','#f3f7f2':'--card',
 '#e0eddf':'--soft','#fff0d9':'--warning-bg','#794600':'--warning',
 '#93421c':'--warning','#bd7c20':'--warning',
 '#2873a2':'--blue','#428db6':'--bar'}

JS='''document.addEventListener('click',event=>{
 const link=event.target.closest('a[data-theme-choice]');if(!link)return;
 const theme=link.dataset.themeChoice;if(theme!=='light'&&theme!=='dark')return;
 event.preventDefault();document.documentElement.dataset.theme=theme;
 const url=new URL(location.href);url.searchParams.set('theme',theme);history.replaceState(null,'',url);
 document.cookie='gruterra_theme='+theme+'; Path=/; Max-Age=31536000; SameSite=Lax'+(location.protocol==='https:'?'; Secure':'');
 document.querySelectorAll('a[data-theme-choice]').forEach(item=>item.setAttribute('aria-current',String(item.dataset.themeChoice===theme)));
});'''


def selected(path,cookie=''):
    value=parse_qs(urlsplit(path).query).get('theme',[''])[0]
    if value in ('light','dark'):return value
    try:
        jar=SimpleCookie();jar.load(cookie)
        value=jar['gruterra_theme'].value if 'gruterra_theme' in jar else ''
    except Exception:value=''
    # Same initial palette in Chrome and the in-app browser.
    return value if value in ('light','dark') else 'light'


def preference_cookie(path,cookie='',secure=False):
    return 'gruterra_theme='+selected(path,cookie)+'; Path=/; Max-Age=31536000; SameSite=Lax'+('; Secure' if secure else '')


def decorate(page,path,cookie='',lang='fr'):
    theme=selected(path,cookie)
    if 'autocomplete="current-password"' not in page:
        for color,var in COLORS.items():page=page.replace(color,'var('+var+')')
        page=page.replace('background:white','background:var(--card)').replace('color:white','color:var(--button-fg)')
    page=page.replace('<html ', '<html data-theme="'+theme+'" ',1)
    page=page.replace('</style>','</style>'+CSS,1)
    route=urlsplit(path).path
    if route not in ('/','/login','/garden','/weather'):route='/login'
    query=parse_qs(urlsplit(path).query)
    label='Appearance' if lang=='en' else 'Apparence'
    links=[]
    for choice,title in [('light','Light' if lang=='en' else 'Clair'),('dark','Dark' if lang=='en' else 'Sombre')]:
        args={'theme':choice,'lang':lang}
        if route=='/login' and query.get('next',[''])[0] in ('/','/garden','/weather'):args['next']=query['next'][0]
        href=escape(route+'?'+urlencode(args),quote=True)
        links.append('<a data-theme-choice="'+choice+'" href="'+href+'" aria-current="'+str(choice==theme).lower()+'">'+title+'</a>')
    nav='<nav class="theme-switch" aria-label="'+label+'"><span>'+label+'</span>'+''.join(links)+'</nav>'
    page=page.replace('<main>','<main>'+nav,1)
    page=page.replace('</html>','<script src="/theme.js" defer></script></html>')
    return page
