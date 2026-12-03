"""Read the owner's public Telegram web archive without credentials.

Only public message content is read. HTML is reduced to a safe, small allow-list.
Source text and automatically assigned editorial tags are stored separately.
"""
from __future__ import annotations
from dataclasses import dataclass,field
from html.parser import HTMLParser
from html import escape
from pathlib import Path
from urllib.parse import urlsplit
from urllib.request import Request,build_opener,ProxyHandler
from datetime import datetime
import hashlib,io,json,os,re,time

ROOT=Path(__file__).resolve().parents[1]
CHANNEL='tsarev_startup'
ARCHIVE=ROOT/'content/telegram'
STATE=ARCHIVE/'state.json'
MAX_PAGES=40
VOID={'br','img','meta','link','input','hr','source','wbr','area','base','embed','param','track','col'}
ALLOWED={'b','strong','i','em','u','s','del','code','pre','blockquote','br','a','span'}

@dataclass
class Node:
    tag:str=''
    attrs:dict=field(default_factory=dict)
    children:list=field(default_factory=list)
    def has_class(self,name):return name in self.attrs.get('class','').split()
    def find_all(self,predicate):
        found=[self] if predicate(self) else []
        for c in self.children:
            if isinstance(c,Node):found.extend(c.find_all(predicate))
        return found
    def first(self,predicate):
        if predicate(self):return self
        for c in self.children:
            if isinstance(c,Node):
                match=c.first(predicate)
                if match is not None:return match
        return None
    def text(self):
        if self.tag=='br':return '\n'
        return ''.join(c.text() if isinstance(c,Node) else c for c in self.children)
    def safe_html(self):
        if self.tag in {'script','style','iframe','object','embed'}:return ''
        inner=''.join(c.safe_html() if isinstance(c,Node) else escape(c) for c in self.children)
        if self.tag=='br':return '<br>'
        if self.tag not in ALLOWED:return inner
        if self.tag=='a':
            href=safe_link(self.attrs.get('href',''))
            if not href:return inner
            return f'<a href="{escape(href,quote=True)}" target="_blank" rel="noopener noreferrer">{inner}</a>'
        return f'<{self.tag}>{inner}</{self.tag}>'

class Parser(HTMLParser):
    def __init__(self):super().__init__(convert_charrefs=True);self.root=Node('root');self.stack=[self.root]
    def handle_starttag(self,tag,attrs):
        n=Node(tag,dict(attrs));self.stack[-1].children.append(n)
        if tag not in VOID:self.stack.append(n)
    def handle_startendtag(self,tag,attrs):self.handle_starttag(tag,attrs);self.handle_endtag(tag)
    def handle_endtag(self,tag):
        for i in range(len(self.stack)-1,0,-1):
            if self.stack[i].tag==tag:self.stack=self.stack[:i];break
    def handle_data(self,data):self.stack[-1].children.append(data)

def safe_link(url):
    if urlsplit(url).scheme.lower() in {'https','http','tg','mailto'}:return url
    return ''

def sanitize(fragment):
    p=Parser();p.feed(fragment)
    return p.root.safe_html()

def parse_page(html):
    p=Parser();p.feed(html)
    messages=p.root.find_all(lambda n:n.has_class('tgme_widget_message'))
    result={};seen=set()
    for m in messages:
        match=re.fullmatch(re.escape(CHANNEL)+r'/(\d+)',m.attrs.get('data-post',''))
        if not match:continue
        ident=int(match[1]);seen.add(ident)
        date=m.first(lambda n:n.tag=='time')
        if date is None or not date.attrs.get('datetime'):continue
        try:datetime.fromisoformat(date.attrs['datetime'])
        except ValueError:continue
        body=m.first(lambda n:n.has_class('tgme_widget_message_text'))
        text=body.text().strip() if body is not None else ''
        rich=body.safe_html() if body is not None else ''
        kinds=[];photos=[]
        for photo in m.find_all(lambda n:n.has_class('tgme_widget_message_photo_wrap')):
            found=re.search(r'url\([\"\']?(.*?)[\"\']?\)',photo.attrs.get('style',''))
            if found and found[1] not in photos:photos.append(found[1])
        if photos:kinds.append('photo')
        for cls,kind in [('tgme_widget_message_video_wrap','video'),('tgme_widget_message_roundvideo_wrap','video'),('tgme_widget_message_voice','voice'),('tgme_widget_message_audio','audio'),('tgme_widget_message_document_wrap','file'),('tgme_widget_message_poll','poll'),('tgme_widget_message_sticker_wrap','sticker')]:
            if m.first(lambda n:n.has_class(cls)) is not None and kind not in kinds:kinds.append(kind)
        forwarded=m.first(lambda n:n.has_class('tgme_widget_message_forwarded_from'))
        forwarded_text=forwarded.text().strip() if forwarded is not None else ''
        if not text and not kinds:
            # Keep media-only messages readable even when Telegram exposes no media URL.
            kinds=['attachment']
        result[ident]={'id':ident,'date':date.attrs['datetime'],'url':f'https://t.me/{CHANNEL}/{ident}',
                       'text':text,'html':rich,'media_types':kinds,'photo_urls':photos[:10],
                       'forwarded':forwarded_text}
    if not result:raise ValueError('Telegram returned no readable public messages; keeping the previous archive')
    return result,seen

def get_bytes(url,max_bytes=12_000_000):
    parts=urlsplit(url)
    if parts.scheme!='https':raise ValueError('HTTPS source required')
    req=Request(url,headers={'User-Agent':'AndreyTsarevBlog/1.0 (+https://andreytsarev.ru/blog/)'})
    opener=build_opener(ProxyHandler({})) if os.environ.get('BLOG_DIRECT_NETWORK')=='1' else build_opener()
    last=None
    for attempt in range(3):
        try:
            with opener.open(req,timeout=25) as response:
                data=response.read(max_bytes+1)
                if len(data)>max_bytes:raise ValueError('Source exceeds the allowed size')
                return data
        except Exception as exc:
            last=exc
            if attempt<2:time.sleep(1.5*(attempt+1))
    raise RuntimeError(f'Could not read public source {parts.hostname}: {last}')

def fetch_page(before=None):
    url=f'https://t.me/s/{CHANNEL}'+(f'?before={int(before)}' if before else '')
    return parse_page(get_bytes(url).decode('utf8'))

def read_archive():
    records={}
    if ARCHIVE.exists():
        for p in sorted(ARCHIVE.glob('20??-??.json')):
            data=json.loads(p.read_text(encoding='utf8'))
            for record in data['posts']:records[record['source']['id']]=record
    state=json.loads(STATE.read_text(encoding='utf8')) if STATE.exists() else {}
    return records,state

def write_json(path,data):
    text=json.dumps(data,ensure_ascii=False,indent=2)+'\n'
    if path.exists() and path.read_text(encoding='utf8')==text:return False
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp=path.with_suffix(path.suffix+'.tmp');tmp.write_text(text,encoding='utf8');tmp.replace(path)
    return True

def save_archive(records,state):
    buckets={}
    for ident in sorted(records):
        record=records[ident];key=record['source']['date'][:7]
        buckets.setdefault(key,[]).append(record)
    for key,posts in buckets.items():write_json(ARCHIVE/f'{key}.json',{'schema':1,'channel':CHANNEL,'posts':posts})
    for path in ARCHIVE.glob('20??-??.json'):
        if path.stem not in buckets:path.unlink()
    write_json(STATE,state)

def text_fingerprint(source):
    return hashlib.sha256((source['text']+'\n'+source.get('forwarded','')).encode()).hexdigest()

def cache_photos(source,old=None):
    from PIL import Image,ImageOps
    old=old or {};images=[]
    for index,url in enumerate(source.pop('photo_urls',[])):
        host=(urlsplit(url).hostname or '').lower()
        if not any(host.endswith(suffix) for suffix in ('.telesco.pe','.telegram-cdn.org','.cdn-telegram.org')):continue
        try:
            raw=get_bytes(url)
            with Image.open(io.BytesIO(raw)) as image:
                image=ImageOps.exif_transpose(image).convert('RGB')
                image.thumbnail((1280,1280))
                output=io.BytesIO();image.save(output,'WEBP',quality=84,method=4)
                content=output.getvalue();digest=hashlib.sha256(content).hexdigest()[:12]
                rel=f'assets/blog/{source["id"]}-{index+1}-{digest}.webp'
                dest=ROOT/'site'/rel;dest.parent.mkdir(parents=True,exist_ok=True)
                if not dest.exists():dest.write_bytes(content)
                images.append({'path':rel,'width':image.width,'height':image.height})
        except Exception as exc:
            print(f'::warning::Photo {source["id"]}/{index+1} could not be refreshed: {type(exc).__name__}')
            previous=old.get('images',[])
            if index<len(previous) and (ROOT/'site'/previous[index]['path']).exists():images.append(previous[index])
    source['images']=images or old.get('images',[])
    return source
