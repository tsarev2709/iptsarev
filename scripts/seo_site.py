"""Persistent SEO for the static site, applied after every blog rebuild.

Source posts remain verbatim. Canonical URLs come from CNAME; metadata is
separate from source content. No fabricated prices, ratings or edit dates.
"""
from pathlib import Path
from html import escape
from html.parser import HTMLParser
import json,re,xml.etree.ElementTree as ET
from blog_source import ROOT,read_archive
from blog_guides import guide_for
from legal_site import build_legal_pages
from open_self_site import build_open_self_pages, schema_nodes as open_self_schema_nodes

SITE=ROOT/'site'
CONFIG=json.loads((ROOT/'content/seo.json').read_text(encoding='utf8'))
LEGACY='https://tsarev2709.github.io/iptsarev/'

class Head(HTMLParser):
    def __init__(self):
        super().__init__();self.title='';self.h1='';self.meta={};self.ld=[]
        self.in_title=False;self.in_h1=False;self.script=None
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='title':self.in_title=True
        if tag=='h1':self.in_h1=True
        if tag=='meta':self.meta[a.get('name',a.get('property',''))]=a.get('content','')
        if tag=='script' and a.get('type')=='application/ld+json':self.script=''
    def handle_endtag(self,tag):
        if tag=='title':self.in_title=False
        if tag=='h1':self.in_h1=False
        if tag=='script' and self.script is not None:
            self.ld.append(json.loads(self.script));self.script=None
    def handle_data(self,data):
        if self.in_title:self.title+=data
        if self.in_h1:self.h1+=data
        if self.script is not None:self.script+=data

def canonical_url(origin,relative):
    relative=Path(relative).as_posix()
    if relative.startswith('/') or '..' in relative.split('/'):raise ValueError('Unsafe page path')
    return origin.rstrip('/')+'/'+relative.removesuffix('index.html')

def attachment_only(source):
    return not source.get('text','').strip() and not source.get('images')

def person(origin):
    return {'@type':'Person','@id':origin+'/#person',**CONFIG['person'],
            'url':origin+'/about/','image':origin+'/assets/approved/portrait.webp'}

def set_meta(head,key,value,property=False):
    name='property' if property else 'name'
    head=re.sub(r'<meta\b[^>]*\b'+name+r'=["\']'+re.escape(key)+r'["\'][^>]*>','',head,flags=re.I)
    return head+f'<meta {name}="{key}" content="{escape(value,quote=True)}">'

def metadata(relative,parsed,record=None):
    if relative in CONFIG['pages']:return CONFIG['pages'][relative].copy()
    title=parsed.title;description=parsed.meta.get('description','')
    if relative.startswith('blog/') and record is None:
        match=re.search(r'/page/(\d+)/',relative);page=int(match[1]) if match else 1
        topic=re.search(r'blog/topics/([^/]+)/',relative)
        base=re.sub(r' — Страница \d+$','',title)
        title=base+(f' — Страница {page}' if page>1 else '')
        description=CONFIG['topics'].get(topic[1],'Опыт Андрея Царёва: предпринимательство, продуктовые гипотезы, первые продажи и работа над своим проектом.') if topic else 'Опыт Андрея Царёва: предпринимательство, продуктовые гипотезы, первые продажи и работа над своим проектом.'
        if page>1:description+=f' Страница {page}.'
    if record:
        source=record['source']
        guide=guide_for(source)
        if guide:
            title=guide['title']+' — Андрей Царёв';description=guide['description']
        if attachment_only(source):
            title=f'Публикация №{source["id"]} из Telegram — Андрей Царёв'
            description='Публикация с вложением из канала «Царёв про стартаперство». Вложение и обсуждение доступны в Telegram.'
    return {'title':title,'description':description}

def schema_graph(origin,relative,meta,parsed,record=None):
    url=canonical_url(origin,relative);pid=origin+'/#person';wid=origin+'/#website'
    nodes=[person(origin),{'@type':'WebSite','@id':wid,'url':origin+'/',
           'name':CONFIG['siteName'],'inLanguage':'ru','publisher':{'@id':pid}}]
    page={'@type':'WebPage','@id':url+'#webpage','url':url,'name':meta['title'],
          'description':meta['description'],'inLanguage':'ru','isPartOf':{'@id':wid}}
    if relative in ['index.html','about/index.html']:page['mainEntity']={'@id':pid}
    if relative=='about/index.html':
        page['@type']='ProfilePage'
        nodes[0]['subjectOf']=[{'@type':'WebPage','url':item['url']} for item in CONFIG['press']]
    if relative=='mentoring/index.html':
        page['mainEntity']={'@id':url+'#service'}
        nodes.append({'@type':'Service','@id':url+'#service','url':url,
          'name':'Менторство для стартапов и своего проекта','serviceType':'Бизнес-трекинг и менторство',
          'description':meta['description'],'provider':{'@id':pid}})
    if record:
        s=record['source'];aid=url+'#article'
        article={'@type':'BlogPosting','@id':aid,'url':url,'headline':parsed.h1.strip(),
            'description':meta['description'],'datePublished':s['date'],
            'mainEntityOfPage':{'@id':page['@id']},'isAccessibleForFree':True,
            'inLanguage':'ru','isBasedOn':s['url'],'publisher':{'@id':pid}}
        guide=guide_for(s)
        if guide:article['dateModified']=guide['updatedOn']
        if not s.get('forwarded'):article['author']={'@type':'Person','@id':pid,'name':CONFIG['person']['name'],'url':origin+'/about/'}
        else:article['creditText']=s['forwarded']
        if s.get('images'):article['image']=[origin+'/'+im['path'] for im in s['images']]
        nodes.append(article);page['mainEntity']={'@id':aid}
    nodes.extend(open_self_schema_nodes(origin,relative))
    if relative=='open-self/index.html':page['mainEntity']={'@id':url+'#calendar'}
    nodes.append(page)
    if relative!='index.html':
        items=[{'@type':'ListItem','position':1,'name':'Главная','item':origin+'/'}]
        if relative.startswith('blog/') and relative!='blog/index.html':items.append({'@type':'ListItem','position':2,'name':'Блог','item':origin+'/blog/'})
        items.append({'@type':'ListItem','position':len(items)+1,'name':parsed.h1.strip() or meta['title'],'item':url})
        nodes.append({'@type':'BreadcrumbList','@id':url+'#breadcrumbs','itemListElement':items})
    return {'@context':'https://schema.org','@graph':nodes}

def local_home(relative):
    depth=len(Path(relative).parent.parts)
    return '../'*depth if depth else './'

def footer_links(text,home):
    def update(match):
        content=re.sub(r'<a\b[^>]*\bdata-seo-link=["\'][^"\']+["\'][^>]*>[\s\S]*?</a>','',match[2])
        content+=f'<a data-seo-link="open-self" href="{home}open-self/">Открыть себя</a><a data-seo-link="mentoring" href="{home}mentoring/">Менторство</a><a data-seo-link="about" href="{home}about/">Обо мне</a><a data-seo-link="privacy" href="{home}privacy/">Персональные данные</a><a data-seo-link="consultations" href="{home}consultations/">О консультациях</a><a data-seo-link="email" href="mailto:tsarev@phystech.edu">tsarev@phystech.edu</a>'
        return match[1]+content+match[3]
    return re.sub(r'(<nav class="footer-links"[^>]*>)([\s\S]*?)(</nav>)',update,text)

def new_page(body,header,footer):
    # Main-page navigation anchors resolve back to the landing page.
    def href(match):
        value=match[1]
        if value.startswith('./'):value='../'+value[2:]
        elif value.startswith('#'):value='../'+value
        return 'href="'+value+'"'
    header=re.sub(r'href="([^"]+)"',href,header)
    footer=re.sub(r'href="([^"]+)"',href,footer)
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#8e67fe"><title>Андрей Царёв</title><link rel="icon" href="../assets/favicon.svg" type="image/svg+xml"><link rel="preload" href="../assets/fonts/neocyr.woff" as="font" type="font/woff" crossorigin><link rel="preload" href="../assets/fonts/athelas-regular.woff" as="font" type="font/woff" crossorigin><link rel="stylesheet" href="../assets/site.css"><link rel="stylesheet" href="../assets/seo.css"></head><body><a class="skip" href="#main">К содержанию</a>{header}<main id="main">{body}</main>{footer}<script src="../assets/site.js" defer></script></body></html>'''

def build_reference_pages(records):
    main=(SITE/'index.html').read_text(encoding='utf8')
    header=re.search(r'<header class="site-header">[\s\S]*?</header>',main)[0]
    footer=re.search(r'<footer class="footer">[\s\S]*?</footer>',main)[0]
    build_legal_pages(SITE,new_page,header,footer)
    build_open_self_pages(SITE,header,footer)
    publications=re.findall(r'<a class="publication"[^>]*href="([^"]+)"[\s\S]*?<strong>([\s\S]*?)</strong>[\s\S]*?</a>',main)
    practice_links=''.join(f'<li><a href="../blog/{item["postId"]}/">{escape(item["label"])}</a></li>' for item in CONFIG.get('readingPaths',[]) if item['postId'] in records and guide_for(records[item['postId']]['source']))
    practice_links='<p>Примеры того, как я разбираю предпринимательские задачи:</p><ul>'+practice_links+'</ul>' if practice_links else ''
    papers=''.join(f'<li><a href="{escape(url,quote=True)}" target="_blank" rel="noopener noreferrer">{title}</a></li>' for url,title in publications)
    press=''.join(f'<li><strong>{escape(item["label"])}</strong> · <a href="{escape(item["url"],quote=True)}">{escape(item["text"])}</a></li>' for item in CONFIG['press'])
    about=f'''<section class="seo-hero"><div class="container"><nav class="seo-breadcrumbs" aria-label="Хлебные крошки"><a href="../">Главная</a><span>Обо мне</span></nav><h1>Андрей Викторович Царёв</h1><p>Предприниматель, бизнес-трекер и ментор. Сооснователь и продуктовый директор Anix.</p><p>Помогаю основателям и специалистам разбирать решения, проверять гипотезы и двигаться к своему делу.</p></div></section>
    <div class="container seo-copy"><section aria-labelledby="experience"><h2 id="experience">Мой опыт</h2><ul><li><strong>Anix.</strong> Соединяю продуктовую стратегию, R&amp;D, режиссуру и предпринимательство. <a href="https://studio.anix-ai.pro/andrey-tsarev/">Мой профиль в Anix Studio</a>.</li><li><strong>Бизнес-трекинг.</strong> Окончил школу трекеров МФТИ. Работал с командами в акселераторах: от научной разработки и выбора сегментов до продуктовых гипотез и первых разговоров с рынком.</li><li><strong>Наука.</strong> Пять лет работал учёным в молекулярной биофизике. На главной собраны пять научных публикаций о структурных исследованиях белков и антимикробных пептидов.</li><li><strong>Театр «Точка».</strong> Авторская, актёрская и режиссёрская работа. Семь лет преподавал драматургию.</li></ul></section>
    <section aria-labelledby="press"><h2 id="press">Обо мне и Anix</h2><ul>{press}</ul></section>
    <section aria-labelledby="practice"><h2 id="practice">С чем ко мне приходят</h2><p>Выбрать приоритет из нескольких направлений, проверить идею, подготовиться к первым продажам, договориться с партнёром или начать свой проект параллельно с наймом.</p><p>Важная часть работы — найти действие, которое ты сможешь попробовать на практике, и разобраться с тем, что мешает его сделать.</p>{practice_links}<a class="button button-primary" href="../mentoring/">Как устроено менторство</a></section>
    <section aria-labelledby="papers"><h2 id="papers">Научные публикации</h2><ul class="seo-proof-list">{papers}</ul></section>
    <section aria-labelledby="profiles"><h2 id="profiles">Где меня найти</h2><ul><li><a href="https://t.me/tsarev2709">Telegram для личного сообщения</a></li><li><a href="https://t.me/tsarev_startup">Канал «Царёв про стартаперство»</a> и <a href="../blog/">архив заметок на сайте</a></li><li><a href="https://www.youtube.com/@tsarev2709">YouTube</a>, <a href="https://vk.com/tsarev2709">ВКонтакте</a></li></ul></section></div>'''
    faq=''.join(f'<details id="{item["id"]}"><summary>{escape(item["question"])}</summary><p>{escape(item["answer"])}</p></details>' for item in CONFIG['faq'])
    selected=[item for item in CONFIG.get('readingPaths',[]) if item['postId'] in records and guide_for(records[item['postId']]['source'])]
    reading='<p>Что почитать по своей задаче:</p><ul>'+''.join(f'<li><a href="../blog/{item["postId"]}/">{escape(item["label"])}</a></li>' for item in selected)+'</ul>' if selected else ''
    mentoring=f'''<section class="seo-hero"><div class="container"><nav class="seo-breadcrumbs" aria-label="Хлебные крошки"><a href="../">Главная</a><span>Менторство</span></nav><h1>Менторство для стартапов и своего проекта</h1><p>Разберём, куда ты хочешь прийти, что сейчас важнее и какой шаг получится проверить на практике.</p><p>Индивидуальная работа с Андреем Царёвым — предпринимателем, бизнес-трекером и сооснователем Anix.</p><div class="actions"><a class="button button-primary" href="mailto:tsarev@phystech.edu">Давай созвонимся</a><a class="button button-secondary" href="../about/">Мой опыт</a></div></div></section>
    <div class="container seo-copy"><section aria-labelledby="clients"><h2 id="clients">С кем я работаю</h2><ul><li>Ты ведёшь проект или бизнес и выбираешь, во что вложить время.</li><li>Умеешь собирать продукт или прототип и хочешь понять, кому он нужен.</li><li>Зарабатываешь на своём навыке и ищешь следующий шаг: новую цену, группы или другой формат.</li><li>Работаешь в найме и хочешь попробовать своё дело.</li></ul><p>Мне важно, чтобы ты учился на практике и пробовал шаги между встречами.</p></section>
    <section aria-labelledby="tasks"><h2 id="tasks">Что можно разобрать</h2><ul><li>Как выбрать приоритет, отложить лишние ветки и решить, продолжать ли проект.</li><li>С каким сегментом провести интервью и как проверить спрос до большой разработки.</li><li>Кому написать для первых B2B-продаж и где останавливается движение к сделке.</li><li>Что собрать с помощью вайбкодинга и кому показать первую версию.</li><li>Как подготовить разговор с сооснователем о ролях и ответственности.</li><li>Как найти действие, на которое сейчас хватит энергии.</li></ul><p>Я не беру на себя роль бизнес-ассистента, ведение рекламных кампаний и юридические заключения. Разработка и внедрение под ключ обсуждаются отдельно.</p></section>
    <section aria-labelledby="process"><h2 id="process">Как проходит работа</h2><p>Условия, стоимость и время согласуем до оплаты. <a href="../consultations/">О консультациях</a> · <a href="../privacy/">Персональные данные</a>.</p><ol><li><strong>Разбираем ситуацию.</strong> Задаю вопросы, смотрим на бизнес-модель, твой опыт и ограничения.</li><li><strong>Выбираем шаг.</strong> Сужаем набор вариантов до действия, которое ты можешь проверить.</li><li><strong>Сверяем результат.</strong> В регулярной работе обсуждаем, что получилось, что помешало и как уточнить следующий шаг.</li></ol></section>
    <section aria-labelledby="examples"><h2 id="examples">Примеры из акселераторов</h2><div class="case-grid"><article class="callout"><h3>Узнать больше о рынке</h3><p>Команде с идеей дополненной реальности для складов не хватало данных. Выбрали гипотезы, которые можно проверить звонками. Команда поговорила с конкурентами и компаниями, которые используют похожие решения.</p></article><article class="callout"><h3>Найти направление для научной разработки</h3><p>В проекте по обнаружению фенольных соединений за две недели работы выбрали сегменты, в которых стоило провести интервью с потенциальными клиентами.</p></article></div>{reading}<p><a href="../about/">Подробнее о моём опыте</a> · <a href="../blog/topics/product/">Заметки о продуктах и проверке идей</a> · <a href="../blog/topics/sales/">Заметки о продажах</a></p></section>
    <section class="seo-faq" aria-labelledby="faq"><h2 id="faq">Вопросы перед встречей</h2>{faq}</section>
    <section aria-labelledby="contact"><h2 id="contact">Хочешь посоветоваться?</h2><p>Напиши, чем ты сейчас занимаешься и о чём хочешь поговорить. С удовольствием обсужу с тобой твой бизнес или проект.</p><a class="button button-primary" href="https://t.me/tsarev2709">Написать Андрею в Telegram</a></section></div>'''
    for rel,body in [('about/index.html',about),('mentoring/index.html',mentoring)]:
        target=SITE/rel;target.parent.mkdir(parents=True,exist_ok=True)
        target.write_text(new_page(body,header,footer),encoding='utf8')

def update_page(path,origin,records):
    relative=path.relative_to(SITE).as_posix();text=path.read_text(encoding='utf8')
    parsed=Head();parsed.feed(text);url=canonical_url(origin,relative);home=local_home(relative)
    match=re.fullmatch(r'blog/(\d+)/index.html',relative)
    record=records.get(int(match[1])) if match else None
    meta=metadata(relative,parsed,record)
    noindex='noindex' in parsed.meta.get('robots','') or bool(record and attachment_only(record['source']))
    start=text.index('<head>')+len('<head>');end=text.index('</head>');head=text[start:end]
    head=re.sub(r'<title>[\s\S]*?</title>',f'<title>{escape(meta["title"])}</title>',head,count=1)
    head=re.sub(r'<link\b[^>]*\brel=["\']canonical["\'][^>]*>','',head,flags=re.I)
    head+=f'<link rel="canonical" href="{url}">'
    head=set_meta(head,'description',meta['description'])
    head=set_meta(head,'robots','noindex,follow' if noindex else 'index,follow,max-image-preview:large')
    for key,value in [('og:title',meta['title']),('og:description',meta['description']),('og:url',url),('og:site_name',CONFIG['siteName']),('og:locale','ru_RU'),('og:type','article' if record else 'profile' if relative=='about/index.html' else 'website')]:head=set_meta(head,key,value,True)
    image=origin+'/'+record['source']['images'][0]['path'] if record and record['source'].get('images') else origin+'/assets/approved/portrait.webp'
    head=set_meta(head,'og:image',image,True)
    for key,value in [('twitter:card','summary_large_image'),('twitter:title',meta['title']),('twitter:description',meta['description']),('twitter:image',image)]:head=set_meta(head,key,value)
    if record:
        head=set_meta(head,'article:published_time',record['source']['date'],True)
        if not record['source'].get('forwarded'):head=set_meta(head,'author',CONFIG['person']['name'])
        else:head=re.sub(r'<meta\b[^>]*\bname=["\']author["\'][^>]*>','',head,flags=re.I)
    head=re.sub(r'<link\b[^>]*\bhref=["\'][^"\']*assets/seo\.css[^"\']*["\'][^>]*>','',head,flags=re.I)
    head+=f'<link rel="stylesheet" href="{home}assets/seo.css?v=20261204">'
    head=re.sub(r'<link\b[^>]*\bhref=["\'][^"\']*assets/legal\.css[^"\']*["\'][^>]*>','',head,flags=re.I)
    head+=f'<link rel="stylesheet" href="{home}assets/legal.css?v=20261204">'
    head=re.sub(r'<script\b[^>]*type=["\']application/ld\+json["\'][^>]*>[\s\S]*?</script>','',head,flags=re.I)
    schema=schema_graph(origin,relative,meta,parsed,record)
    head+='<script type="application/ld+json">'+json.dumps(schema,ensure_ascii=False,separators=(',',':')).replace('</','<\\/')+'</script>'
    text=text[:start]+head+text[end:]
    text=footer_links(text,home)
    if record:
        text=re.sub(r'<p class="seo-byline">[\s\S]*?</p>','',text)
        byline=f'<p class="seo-byline">Автор: <a href="{home}about/">Андрей Царёв</a></p>' if not record['source'].get('forwarded') else '<p class="seo-byline">Пересланная публикация из архива канала. Источник указан ниже.</p>'
        text=re.sub(r'(<h1 class="blog-post-title">[\s\S]*?</h1>)',lambda m:m[1]+byline,text,count=1)
    if relative=='index.html' and 'id="mentoring-details"' not in text:
        pos=text.index('<section class="section" id="roadmap"');section_end=text.index('</section>',pos)
        block=text[pos:section_end]
        block=block.replace('</div>\n    </div>\n  </div>',f'</div><p class="seo-context-link" id="mentoring-details"><a href="./mentoring/">Как устроено менторство</a> · <a href="./about/">Мой опыт</a></p>\n    </div>\n  </div>',1)
        text=text[:pos]+block+text[section_end:]
    if path.read_text(encoding='utf8')!=text:path.write_text(text,encoding='utf8')
    return not noindex,url

def apply_seo(records=None):
    origin='https://'+(SITE/'CNAME').read_text(encoding='utf8').strip()
    if records is None:records,_=read_archive()
    build_reference_pages(records)
    urls=[]
    for path in sorted(SITE.rglob('index.html')):
        indexable,url=update_page(path,origin,records)
        if indexable:urls.append(url)
    ns='http://www.sitemaps.org/schemas/sitemap/0.9';ET.register_namespace('',ns)
    root=ET.Element('{'+ns+'}urlset')
    for url in urls:
        entry=ET.SubElement(root,'{'+ns+'}url');ET.SubElement(entry,'{'+ns+'}loc').text=url
        match=re.fullmatch(re.escape(origin)+r'/blog/(\d+)/',url)
        guide=guide_for(records[int(match[1])]['source']) if match and int(match[1]) in records else None
        if guide:ET.SubElement(entry,'{'+ns+'}lastmod').text=guide['updatedOn']
        elif url in (origin+'/about/',origin+'/mentoring/',origin+'/blog/'):
            ET.SubElement(entry,'{'+ns+'}lastmod').text='2026-12-16'
    (SITE/'sitemap.xml').write_bytes(ET.tostring(root,encoding='utf-8',xml_declaration=True))
    (SITE/'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {origin}/sitemap.xml\n',encoding='utf8')
    print(json.dumps({'seo_pages':len(urls),'origin':origin,'reference_pages':['about/','mentoring/']},ensure_ascii=False))

if __name__=='__main__':apply_seo()

