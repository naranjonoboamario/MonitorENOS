import os, json, time, re, threading, base64, hmac, html, unicodedata, urllib.request, urllib.parse, urllib.error, xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
from pathlib import Path
from email.utils import parsedate_to_datetime
from datetime import datetime, timezone
import hashlib
ROOT=Path(__file__).parent
VERSION='2.0.0'
try:
    USERS=json.loads(os.environ.get('DASHBOARD_USERS','{}'))
    assert isinstance(USERS,dict) and USERS and all(isinstance(k,str) and k and ':' not in k and isinstance(v,str) and len(v)>=12 for k,v in USERS.items())
except Exception: raise SystemExit('DASHBOARD_USERS debe ser un objeto JSON con usuarios y contraseñas de al menos 12 caracteres.')
CONFIG=json.loads((ROOT/'sources.json').read_text())
PROVINCES=CONFIG['provinces']
TTL=7*86400
lock=threading.RLock(); state={'items':{},'channels':{},'updated':None}; manual={}
def norm(s):return ''.join(c for c in unicodedata.normalize('NFD',s.lower()) if unicodedata.category(c)!='Mn')
def clean(s):return re.sub(r'\s+',' ',html.unescape(re.sub('<[^>]+>',' ',s or ''))).strip()
def stamp(s):
    try:
        d=datetime.fromisoformat(s.replace('Z','+00:00'))
    except Exception:
        try:d=parsedate_to_datetime(s)
        except Exception:return None
    return (d if d.tzinfo else d.replace(tzinfo=timezone.utc)).timestamp()
def safeurl(s):
    try:return isinstance(s,str) and urllib.parse.urlsplit(s).scheme in ('https','http') and bool(urllib.parse.urlsplit(s).hostname)
    except:return False
def domain(s):
    try:return (urllib.parse.urlsplit(s).hostname or '').removeprefix('www.')
    except:return ''
def matches(host,domains):return any(host==d or host.endswith('.'+d) for d in domains)
def locate(s):
    t=norm(s)
    return [p for p,aliases in PROVINCES.items() if any(re.search(r'(?<!\w)'+re.escape(norm(a))+r'(?!\w)',t) for a in [p]+aliases)]
TOPICS={
 'Alerta meteorológica':r'alerta|advertencia|pronostic|meteorolog|torment|precipit|temperatura|oleaje|aguaje|erfen|en os|enos|el nino|climatic',
 'Inundación / deslizamiento':r'inund|desliz|deslav|aluvion|desbord|socav|crecid|hundim|aneg|lluvia|aguacero|riada',
 'Impacto humano':r'familia|afectad|damnific|evacu|alberg|desplaz|viviend|rescat|aislad|fallec|herid',
 'Vías y servicios':r'carretera|vial|\bvia\b|puente|movilidad|agua potable|alcantarill|electric|servicio|escuela|hospital|salud',
 'Respuesta y asistencia':r'coe\b|emergencia|asistenc|humanitari|ayuda|entrega|respuesta|activacion|gestion de riesgos|declaratoria',
 'Medios de vida':r'cultivo|agricult|ganad|cosecha|pesca|camaron|productiv|econom|sequ[ií]a'
}
HAZARD=r'\b(el nino|enos|erfen|lluv\w*|precipit\w*|inund\w*|aneg\w*|desliz\w*|deslav\w*|aluvion\w*|desbord\w*|socav\w*|crecid\w*|aguacer\w*|torment\w*|sequ[ií]\w*|oleaje|aguaje|meteorolog\w*|flood\w*|landslide\w*|rain\w*)\b'
COUNTRY=r'\b(ecuador|ecuatorian\w*|in amhi|inamhi|inocar|sngr|ecu 911)\b'
SOCIAL=['x.com','twitter.com','facebook.com','instagram.com','tiktok.com','youtube.com','youtu.be','reddit.com','bsky.app','threads.net','threads.com','t.me','mastodon.social']
def item(title,url,source,date,kind,extra='',host='',trusted_geo=False,forced=False):
    title=clean(title)[:650]; extra=clean(extra)[:900]; s=norm(title+' '+extra)
    if not (title and safeurl(url)) or (date and (date<time.time()-TTL or date>time.time()+86400)):return None
    locations=locate(s)
    if not forced and not re.search(HAZARD,s):return None
    if not trusted_geo and not locations and not re.search(COUNTRY,s):return None
    if not forced and re.search(r'\b(venezuela|colombia|peru|bolivia|mexico|espana|argentina|chile)\b',s) and not re.search(COUNTRY,s) and not trusted_geo:return None
    if matches(host or domain(url),SOCIAL):kind='social'
    if kind=='news' and matches(host,CONFIG['official']):kind='official'
    elif kind=='news' and matches(host,CONFIG['local']):kind='local'
    tags=[k for k,v in TOPICS.items() if re.search(v,s)] or ['Seguimiento ENOS']
    return {'id':hashlib.sha256((norm(title)+'|'+norm(source)).encode()).hexdigest()[:20],'title':title,'url':url,'source':source[:120],'ts':date,'first_seen':time.time(),'kind':kind,'provinces':locations,'tags':tags,'explicit':bool(re.search(r'\b(el nino|enos|erfen)\b',s)),'excerpt':extra[:280] if kind in ('social','manual') else ''}
def get(url,headers=None):
    h={'User-Agent':'ENOSMonitor/2.0 (public information monitoring)','Accept':'*/*'}
    h.update(headers or {})
    with urllib.request.urlopen(urllib.request.Request(url,headers=h),timeout=12) as r:return r.read(3000000)
def url(base,**params):return base+'?'+urllib.parse.urlencode(params)
QUERY='("El Niño" OR ENOS OR inundaciones OR lluvias OR deslizamientos OR desbordamiento OR socavones OR sequía OR aluvión OR oleaje OR aguaje)'
def google(q):return url('https://news.google.com/rss/search',q=q+' when:7d',hl='es-419',gl='EC',ceid='EC:es-419')
def rss(spec):
    root=ET.fromstring(get(spec['url'])); out=[]
    entries=root.findall('.//item')
    for i in entries[:100]:
        src=i.find('source'); source=(src.text if src is not None else None) or spec['name']
        host=domain(src.get('url','')) if src is not None else domain(spec['url'])
        title=i.findtext('title') or ''; link=i.findtext('link') or ''
        if title.endswith(' - '+source):title=title[:-len(source)-3]
        kind='news' if domain(spec['url'])=='news.google.com' and spec['kind']!='social' else spec['kind']
        x=item(title,link,source,stamp(i.findtext('pubDate') or ''),kind,i.findtext('description') or '',host,spec.get('geo',False),spec.get('forced',False))
        if x:out.append(x)
    for i in root.findall('.//{http://www.w3.org/2005/Atom}entry')[:100]:
        ns='{http://www.w3.org/2005/Atom}'; l=i.find(ns+'link')
        x=item(i.findtext(ns+'title') or '',l.get('href','') if l is not None else '',spec['name'],stamp(i.findtext(ns+'published') or i.findtext(ns+'updated') or ''),spec['kind'],i.findtext(ns+'content') or i.findtext(ns+'summary') or '',domain(spec['url']),spec.get('geo',False))
        if x:out.append(x)
    return out
def bsky(spec):
    data=json.loads(get(url('https://public.api.bsky.app/xrpc/app.bsky.feed.searchPosts',q=spec['q'],sort='latest',limit=50)))
    out=[]
    for p in data.get('posts',[]):
        text=p.get('record',{}).get('text',''); uri=p.get('uri',''); parts=uri.split('/')
        if len(parts)<5:continue
        x=item(text[:220],'https://bsky.app/profile/'+parts[2]+'/post/'+parts[-1],'Bluesky',stamp(p.get('record',{}).get('createdAt','')),'social',text, trusted_geo=False)
        if x:out.append(x)
    return out
def xsearch(spec):
    data=json.loads(get(url('https://api.x.com/2/tweets/search/recent',query='(lluvias OR inundaciones OR deslizamientos OR "El Niño" OR ENOS) (Ecuador OR Manabí OR Esmeraldas OR Guayas OR "Santa Elena" OR "Los Ríos" OR Machala OR Manta) -is:retweet lang:es',max_results=50,**{'tweet.fields':'created_at'}),{'Authorization':'Bearer '+os.environ['X_BEARER_TOKEN']}))
    return [v for p in data.get('data',[]) if (v:=item(p['text'][:220],'https://x.com/i/web/status/'+p['id'],'X',stamp(p.get('created_at','')),'social',p['text']))]
def yt(spec):
    data=json.loads(get(url('https://www.googleapis.com/youtube/v3/search',part='snippet',type='video',q='Ecuador lluvias inundaciones El Niño',order='date',maxResults=30,publishedAfter=datetime.fromtimestamp(time.time()-TTL,timezone.utc).isoformat().replace('+00:00','Z'),key=os.environ['YOUTUBE_API_KEY'])))
    return [v for p in data.get('items',[]) if p.get('id',{}).get('videoId') and (v:=item(p['snippet']['title'],'https://www.youtube.com/watch?v='+p['id']['videoId'],'YouTube',stamp(p['snippet'].get('publishedAt','')),'social',p['snippet'].get('description','')))]
FEEDS=[]
def add(name,u,kind='news',geo=False,interval=180,method='rss',**kw):FEEDS.append(dict(name=name,url=u,kind=kind,geo=geo,interval=interval,method=method,**kw))
add('Panorama nacional',google(QUERY+' Ecuador'),geo=False,interval=90)
add('Respuesta humanitaria',google('(ENOS OR "El Niño" OR lluvias OR inundaciones) (ayuda OR asistencia OR COE OR evacuación OR emergencia) Ecuador'),interval=120)
for p,aliases in PROVINCES.items():
    loc=' OR '.join('"'+s+'"' for s in [p]+aliases[:4])
    add('Territorio · '+p,google(QUERY+' ('+loc+') Ecuador'),interval=240)
for key,kind in [('official','official'),('local','local'),('national','news'),('international','news'),('community','local')]:
    ds=CONFIG[key]
    for i in range(0,len(ds),4):
        group=ds[i:i+4];add(key+' · '+', '.join(group),google(QUERY+' ('+' OR '.join('site:'+d for d in group)+')'+(' Ecuador' if key=='international' else '')),kind,geo=key!='international',interval=300)
for d in CONFIG['rss']:add(d['name'],d['url'],d['kind'],geo=d.get('geo',False),interval=d.get('interval',180),forced=d.get('forced',False))
for d in SOCIAL:
    add('Indexación pública · '+d,google(QUERY+' Ecuador site:'+d),'social',interval=600)
for q in ['inundaciones Ecuador','lluvias Ecuador','El Niño Ecuador']:
    add('Bluesky · '+q,'','social',interval=300,method='bsky',q=q)
if os.environ.get('X_BEARER_TOKEN'):add('X API reciente','','social',interval=900,method='x')
if os.environ.get('YOUTUBE_API_KEY'):add('YouTube API','','social',interval=3600,method='yt')
try:
    for d in json.loads(os.environ.get('EXTRA_FEEDS','[]')):
        if safeurl(d['url']):add(d['name'],d['url'],d.get('kind','local'),geo=False,interval=300)
except Exception: print('EXTRA_FEEDS inválido; no se añadió.',flush=True)
def fetch(f):
    try:return {'ok':True,'count':len(xs:= {'rss':rss,'bsky':bsky,'x':xsearch,'yt':yt}[f['method']](f))},xs
    except urllib.error.HTTPError as e:return {'ok':False,'count':0,'error':'HTTP '+str(e.code)},[]
    except Exception as e:return {'ok':False,'count':0,'error':type(e).__name__},[]
def cycle():
    due={f['name']:0 for f in FEEDS}
    for f in FEEDS:state['channels'][f['name']]={'status':'pendiente','count':0}
    with ThreadPoolExecutor(max_workers=6) as pool:
        while True:
            now=time.time()
            batch=[f for f in FEEDS if due[f['name']]<=now][:12]
            if not batch:time.sleep(5);continue
            for f,(status,items) in zip(batch,pool.map(fetch,batch)):
                now=time.time();due[f['name']]=now+f['interval']
                with lock:
                    state['channels'][f['name']]={**status,'status':'ok' if status['ok'] else 'error','at':now}
                    for x in items:
                        prev=state['items'].get(x['id'])
                        if prev:
                            x['first_seen']=prev['first_seen']
                            rank={'official':3,'local':2,'news':1,'social':4}
                            if rank.get(prev['kind'],0)>rank.get(x['kind'],0):x['kind']=prev['kind']
                        state['items'][x['id']]=x
                    for k,v in list(state['items'].items()):
                        if (v['ts'] or v['first_seen'])<now-TTL:del state['items'][k]
                    if len(state['items'])>3000:
                        state['items']=dict(sorted(state['items'].items(),key=lambda kv:kv[1]['ts'] or kv[1]['first_seen'],reverse=True)[:3000])
                    state['updated']=now
class Handler(BaseHTTPRequestHandler):
    def auth(self):
        try:
            raw=self.headers.get('Authorization','')
            if not raw.lower().startswith('basic '):return False
            b=base64.b64decode(raw[6:],validate=True)
            try:decoded=b.decode('utf-8')
            except UnicodeDecodeError:decoded=b.decode('latin-1')
            u,p=decoded.split(':',1)
            return u in USERS and hmac.compare_digest(p.encode(),USERS[u].encode())
        except Exception:return False
    def send(self,code,body,mime='application/json; charset=utf-8'):
        if not isinstance(body,bytes):body=json.dumps(body,ensure_ascii=False).encode()
        self.send_response(code)
        if code==401:self.send_header('WWW-Authenticate','Basic realm="Ecuador ENOS", charset="UTF-8"')
        self.send_header('Content-Type',mime);self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff');self.send_header('X-Frame-Options','DENY');self.send_header('Referrer-Policy','no-referrer');self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
    def do_GET(self):
        path=urllib.parse.urlsplit(self.path).path
        if path=='/health':return self.send(200,{'status':'ok','version':VERSION})
        if not self.auth():return self.send(401,{'error':'Acceso restringido'})
        if path=='/':return self.send(200,(ROOT/'index.html').read_bytes(),'text/html; charset=utf-8')
        if path=='/api':
            with lock:
                now=time.time()
                for k,v in list(manual.items()):
                    if v['first_seen']<now-TTL:del manual[k]
                data={'version':VERSION,'updated':state['updated'],'items':sorted([*state['items'].values(),*manual.values()],key=lambda x:x['ts'] or x['first_seen'],reverse=True),'channels':[{'name':k,**v} for k,v in state['channels'].items()],'links':CONFIG['links'],'provinces':list(PROVINCES),'topics':list(TOPICS),'optional':{'X':bool(os.environ.get('X_BEARER_TOKEN')),'YouTube':bool(os.environ.get('YOUTUBE_API_KEY'))}}
            return self.send(200,data)
        return self.send(404,{'error':'No encontrado'})
    def do_POST(self):
        if not self.auth():return self.send(401,{'error':'Acceso restringido'})
        if self.path!='/report' or self.headers.get('X-ENOS-Client')!='1' or self.headers.get('Content-Type','').split(';')[0]!='application/json':return self.send(403,{'error':'Solicitud no admitida'})
        try:
            n=int(self.headers.get('Content-Length',0))
            if not 0<n<=5000:raise ValueError()
            r=json.loads(self.rfile.read(n)); t=clean(r['title']); u=r['url'].strip(); province=r['province']; platform=r['platform']
            if not 10<=len(t)<=220 or not safeurl(u) or province not in PROVINCES or platform not in ['X','Facebook','Instagram','TikTok','YouTube','Bluesky','Reddit','WhatsApp / Telegram','Otro']:raise ValueError()
            v=item(t,u,'Reporte incorporado · '+platform,time.time(),'manual',trusted_geo=True,forced=True);v['kind']='manual';v['provinces']=[province]
            with lock:
                if len(manual)>=500:return self.send(429,{'error':'Límite de reportes alcanzado'})
                manual[v['id']]=v
            return self.send(201,{'status':'ok'})
        except Exception:return self.send(400,{'error':'Revise titular, enlace público y provincia.'})
    def log_message(self,fmt,*args):
        if self.path not in ('/api','/health'):super().log_message(fmt,*args)
if __name__=='__main__':
    threading.Thread(target=cycle,daemon=True).start()
    print('ENOS monitor '+VERSION+' | '+str(len(FEEDS))+' canales configurados',flush=True)
    ThreadingHTTPServer(('0.0.0.0',int(os.environ.get('PORT','8080'))),Handler).serve_forever()
