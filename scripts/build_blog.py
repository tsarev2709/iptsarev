#!/usr/bin/env python3
"""Render a complete static blog, topic archives and latest-post home section."""
from pathlib import Path
from datetime import datetime,timezone,timedelta
from html import escape
import json,math,re,xml.etree.ElementTree as ET
from blog_source import ROOT,read_archive,write_json,Parser
from blog_tags import TOPICS
from blog_guides import GUIDES, guide_for, guide_title, guide_excerpt, guide_search_text, guide_blocks, photo_description

SITE=ROOT/'site';BLOG=SITE/'blog';PAGE_SIZE=12
DOMAIN=(SITE/'CNAME').read_text(encoding='utf8').strip()
ORIGIN='https://'+DOMAIN
MAIN=SITE/'index.html'
START='<!-- BLOG_LATEST_START -->';END='<!-- BLOG_LATEST_END -->'
ASSET_VERSION='20261204'

def display_date(value):
    d=datetime.fromisoformat(value).astimezone(timezone(timedelta(hours=3)))
    months=['января','февраля','марта','апреля','мая','июня','июля','августа','сентября','октября','ноября','декабря']
    return f'{d.day} {months[d.month-1]} {d.year}'

def publication_count(n):
    if 11<=n%100<=14:word='публикаций'
    else:word='публикация' if n%10==1 else 'публикации' if 2<=n%10<=4 else 'публикаций'
    return f'{n} {word}'

def plain_title(source):
    if source['text'].strip():
        line=source['text'].strip().split('\n',1)[0].strip()
        if len(line)>145:line=line[:142].rsplit(' ',1)[0]+'…'
        return line
    if 'photo' in source['media_types']:return 'Фотозаметка из канала'
    if 'video' in source['media_types']:return 'Видео из канала'
    return 'Публикация из канала'

def excerpt(source,limit=230):
    text=source['text'];parts=text.split('\n',1)
    body=parts[1].strip() if len(parts)>1 else ''
    if len(parts[0])>145:body=text
    text=re.sub(r'\s+',' ',body)
    if len(text)>limit:text=text[:limit].rsplit(' ',1)[0]+'…'
    if not text and source['media_types']:return 'Открыть публикацию и вложения.'
    return text

def post_meta(record):
    source=record['source']
    tags=[key for key in record['editorial']['tags'] if key in TOPICS] or ['notes']
    return {'id':source['id'],'date':source['date'],'title':guide_title(source,plain_title(source)),'excerpt':guide_excerpt(source,excerpt(source)),
            'topics':[{'id':key,'label':TOPICS[key]['label']} for key in tags],
            'image':source.get('images',[None])[0] if source.get('images') else None,
            'searchText':guide_search_text(source)}

def tags_html(record,home='',links=False):
    items=[]
    for key in record['editorial']['tags']:
        if key not in TOPICS:continue
        label=escape(TOPICS[key]['label'])
        if links:items.append(f'<a class="blog-card-topic" href="{home}blog/topics/{key}/">{label}</a>')
        else:items.append(f'<span class="blog-card-topic">{label}</span>')
    return '<div class="blog-card-topics">'+''.join(items)+'</div>'

def card(record,home):
    source=record['source'];ident=source['id'];url=f'{home}blog/{ident}/';images=source.get('images',[])
    photo=''
    if images:
        im=images[0];photo=f'<a class="blog-card-image" href="{url}" tabindex="-1" aria-hidden="true"><img src="{home}{im["path"]}" width="{im["width"]}" height="{im["height"]}" alt="" loading="lazy"></a>'
    desc=guide_excerpt(source,excerpt(source))
    return f'''<article class="blog-card">{photo}<div class="blog-card-meta"><time datetime="{escape(source['date'])}">{display_date(source['date'])}</time></div>{tags_html(record)}<h3><a href="{url}">{escape(guide_title(source,plain_title(source)))}</a></h3>{'<p>'+escape(desc)+'</p>' if desc else ''}<a class="blog-read" href="{url}">Читать на сайте</a></article>'''

def rewrite_links(fragment,home):
    def href(match):
        value=match[1]
        if value.startswith('./'):return 'href="'+home+value[2:]+'"'
        if value.startswith('#'):return 'href="'+home+value+'"'
        return match[0]
    return re.sub(r'href="([^\"]*)"',href,fragment)

def layout(body,title,description,relative,header,footer,ld=None):
    depth=len(Path(relative).parent.parts);home='../'*depth
    canonical=ORIGIN+'/'+str(Path(relative).parent).replace('\\','/').strip('.')+'/'
    canonical=canonical.replace(ORIGIN+'//',ORIGIN+'/')
    schema=f'<script type="application/ld+json">{json.dumps(ld,ensure_ascii=False).replace("</","<\\/")}</script>' if ld else ''
    version='20261216' if 'data-blog-catalog' in body else ASSET_VERSION
    return f'''<!doctype html><html lang="ru"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><meta name="theme-color" content="#8e67fe"><title>{escape(title)}</title><meta name="description" content="{escape(description,quote=True)}"><link rel="canonical" href="{canonical}"><link rel="icon" type="image/svg+xml" href="{home}assets/favicon.svg"><link rel="preload" href="{home}assets/fonts/neocyr.woff" as="font" type="font/woff" crossorigin><link rel="preload" href="{home}assets/fonts/athelas-regular.woff" as="font" type="font/woff" crossorigin><link rel="stylesheet" href="{home}assets/site.css"><link rel="stylesheet" href="{home}assets/blog.css?v={version}"><link rel="alternate" type="application/rss+xml" title="Царёв про стартаперство" href="{home}blog/feed.xml"><meta property="og:type" content="{'article' if ld else 'website'}"><meta property="og:title" content="{escape(title,quote=True)}"><meta property="og:description" content="{escape(description,quote=True)}"><meta property="og:url" content="{canonical}"><meta property="og:image" content="{ORIGIN}/assets/approved/portrait.webp">{schema}</head><body class="blog-page"><a class="skip" href="#main">К содержанию</a>{rewrite_links(header,home)}<main id="main">{body}</main>{rewrite_links(footer,home)}<script src="{home}assets/site.js" defer></script><script src="{home}assets/blog.js?v={version}" defer></script></body></html>'''

def save_page(relative,html):
    dest=SITE/relative;dest.parent.mkdir(parents=True,exist_ok=True)
    if not dest.exists() or dest.read_text(encoding='utf8')!=html:dest.write_text(html,encoding='utf8')

def bottom():
    return '<section class="blog-bottom"><div class="container"><div><h2>Хочешь обсудить своё дело?</h2><p>Напиши мне. Буду рад поговорить.</p></div><a class="button" href="mailto:tsarev@phystech.edu">Давай созвонимся</a></div></section>'

def topic_archive(records,topic,page,header,footer,featured=None):
    if topic:
        relative=f'blog/topics/{topic}/'+(f'page/{page}/index.html' if page>1 else 'index.html')
    else:relative=f'blog/'+(f'page/{page}/index.html' if page>1 else 'index.html')
    depth=len(Path(relative).parent.parts);home='../'*depth;blogbase=home+'blog/'
    visible=records[(page-1)*PAGE_SIZE:page*PAGE_SIZE]
    label=TOPICS[topic]['label'] if topic else 'Блог'
    hero=f'''<section class="blog-hero"><div class="container blog-hero-grid"><div><h1>{escape(label)}</h1><p>Про предпринимательство,<br>решения и первые шаги.</p></div><div class="blog-channel"><a class="blog-channel-name" href="https://t.me/tsarev_startup" target="_blank" rel="noopener noreferrer">Царёв про стартаперство</a><p>Заметки из практики, новые идеи и мысли, которыми хочется поделиться.</p><a class="button" href="https://t.me/tsarev_startup" target="_blank" rel="noopener noreferrer">Подписаться на канал</a></div></div></section>'''
    selection=''
    if featured is not None and not topic and page==1:
        s=featured['source']
        selection=f'''<div class="blog-featured" data-blog-featured><div><div class="blog-card-meta">С чего начать · {display_date(s['date'])}</div><h2>{escape(guide_title(s,plain_title(s)))}</h2></div><div><p>{escape(guide_excerpt(s,excerpt(s,205),205))}</p><a class="blog-read" href="{blogbase}{s['id']}/">Читать публикацию</a></div></div>'''
        # Links to the selected originals stay visible without the search script.
        from seo_site import CONFIG
        available={r['source']['id'] for r in records if guide_for(r['source'])}
        links=''.join(f'<li><a href="{blogbase}{item["postId"]}/">{escape(item["label"])}</a></li>'
                      for item in CONFIG.get('readingPaths',[]) if item['postId'] in available)
        if links:
            selection=f'<nav class="blog-featured blog-guides" data-blog-featured aria-label="Практические разборы"><div><h2>С чего начать</h2><p>Выбери, что хочешь проверить в своём проекте.</p></div><ol>{links}</ol></nav>'
    filters=[f'<a class="blog-tag" data-blog-topic="" aria-current="{str(not topic).lower()}" href="{blogbase}">Все темы</a>']
    for key,t in TOPICS.items():
        filters.append(f'<a class="blog-tag" data-blog-topic="{key}" aria-current="{str(topic==key).lower()}" href="{blogbase}topics/{key}/">{escape(t["label"])}</a>')
    pages=max(1,math.ceil(len(records)/PAGE_SIZE));pagination=''
    base=blogbase+(f'topics/{topic}/' if topic else '')
    if page>1:pagination+=f'<a class="button button-secondary" href="{base+(f"page/{page-1}/" if page>2 else "")}">Предыдущие</a>'
    pagination+=f'<span>Страница {page} из {pages}</span>'
    if page<pages:pagination+=f'<a class="button button-primary" href="{base}page/{page+1}/">Следующие</a>'
    if pages>1:
        numbers=''.join(f'<a href="{base if n==1 else base+"page/"+str(n)+"/"}" aria-label="Страница {n}">{n}</a>'
                        if n!=page else f'<span aria-current="page">{n}</span>' for n in range(1,pages+1))
        pagination+=f'<div class="blog-numbers">{numbers}</div>'
    body=hero+f'''<section class="blog-content"><div class="container" data-blog-catalog data-blog-base="{blogbase}" data-topic="{topic or ''}" data-page="{page}">{selection}<div class="blog-tools"><h2>Публикации</h2><label><span class="blog-search-label">Поиск по всем постам</span><input class="blog-search" data-blog-search type="search" placeholder="Найти пост" aria-label="Поиск по всем постам"></label></div><nav class="blog-tags" aria-label="Темы публикаций">{''.join(filters)}</nav><p class="blog-count blog-search-status" data-blog-status aria-live="polite">{publication_count(len(records))}</p><div class="blog-grid" data-blog-grid>{''.join(card(r,home) for r in visible) or '<p class="blog-empty">Публикации скоро появятся.</p>'}</div><nav class="blog-pagination" data-blog-pagination aria-label="Страницы архива">{pagination}</nav><button class="button blog-load-more" data-blog-more type="button" hidden>Показать ещё</button></div></section>'''+bottom()
    save_page(relative,layout(body,('Блог' if not topic else label)+' — Андрей Царёв',f'Публикации Андрея Царёва из Telegram. {label}: опыт предпринимательства, проекты, решения и новые идеи.',relative,header,footer))
    return relative

def body_without_title(source):
    html=source['html']
    parts=re.split(r'<br\s*/?>',html,maxsplit=1,flags=re.I)
    if len(parts)==2:
        parser=Parser();parser.feed(parts[0])
        # Remove only a fully closed headline. Cross-line formatting stays intact.
        if parser.root.text().strip()==plain_title(source) and len(parser.stack)==1:
            return re.sub(r'^(?:\s*<br>)+','',parts[1])
    return html

def article(record,records,header,footer):
    s=record['source'];ident=s['id'];relative=f'blog/{ident}/index.html';home='../../'
    caption=escape(photo_description(s) or 'Изображение из публикации Андрея Царёва',quote=True)
    images=''.join(f'<figure><img src="{home}{im["path"]}" width="{im["width"]}" height="{im["height"]}" alt="{caption}" loading="lazy"></figure>' for im in s.get('images',[]))
    media=f'<div class="blog-media">{images}</div>' if images else ''
    other=set(s['media_types'])-{'photo'}
    attachment=''
    if other or ('photo' in s['media_types'] and not images):attachment=f'<div class="blog-attachment">В публикации есть вложение. <a href="{s["url"]}" target="_blank" rel="noopener noreferrer">Открыть его в Telegram</a></div>'
    forwarded=f'<p class="blog-forwarded">{escape(s["forwarded"])}</p>' if s.get('forwarded') else ''
    guide=guide_for(s);summary,practice=guide_blocks(s)
    tags=set(record['editorial']['tags'])
    related=sorted((r for r in records if r['source']['id']!=ident and tags.intersection(r['editorial']['tags'])),key=lambda r:len(tags.intersection(r['editorial']['tags'])),reverse=True)[:3]
    if guide:
        chosen=[next((r for r in records if r['source']['id']==i and not r['source'].get('forwarded')),None) for i in guide.get('relatedIds',[])]
        chosen=[r for r in chosen if r]
        related=chosen
    recommendations='<section class="blog-related"><div class="container"><h2>Ещё по теме</h2><div class="blog-grid">'+''.join(card(r,home) for r in related)+'</div></div></section>' if related else ''
    if guide:recommendations=recommendations.replace('class="blog-related"','class="blog-related blog-guide-related"',1)
    body=f'''<div class="container"><nav class="blog-breadcrumbs" aria-label="Хлебные крошки"><a href="{home}">Главная</a><a href="../">Блог</a><span>Публикация</span></nav><header class="blog-post-header"><div class="blog-card-meta"><time datetime="{s['date']}">{display_date(s['date'])}</time></div><h1 class="blog-post-title">{escape(guide_title(s,plain_title(s)))}</h1>{tags_html(record,home,True)}<a class="blog-original" href="{s['url']}" target="_blank" rel="noopener noreferrer">Оригинал и обсуждение в Telegram</a></header><div class="blog-post-layout"><article class="blog-article">{summary}{forwarded}{media}{attachment}<div class="blog-post-copy">{body_without_title(s)}</div><div class="blog-post-source">Источник: <a href="{s['url']}" target="_blank" rel="noopener noreferrer">«Царёв про стартаперство»</a>. Текст публикации сохранён.</div>{practice}</article><aside class="blog-post-aside"><h2>Продолжим разговор?</h2><p>Если хочешь посоветоваться о своём бизнесе или проекте — напиши мне.</p><a class="button" href="https://t.me/tsarev2709" target="_blank" rel="noopener noreferrer">Написать Андрею</a></aside></div></div>{recommendations}{bottom()}'''
    ld={'@context':'https://schema.org','@type':'BlogPosting','headline':plain_title(s),'datePublished':s['date'],'author':{'@type':'Person','name':'Андрей Царёв','url':ORIGIN+'/'},'mainEntityOfPage':ORIGIN+f'/blog/{ident}/','isAccessibleForFree':True,'inLanguage':'ru','isBasedOn':s['url']}
    save_page(relative,layout(body,guide_title(s,plain_title(s))+' — Андрей Царёв',guide_excerpt(s,excerpt(s,165) or plain_title(s),165),relative,header,footer,ld))
    return relative

def add_navigation():
    for rel in ['index.html','pharma/index.html','medtech/index.html','roadmap-options/index.html']:
        path=SITE/rel;text=path.read_text(encoding='utf8');home='../'*len(Path(rel).parent.parts)
        # main's parent is '.', with no parts.
        if rel=='index.html':home='./'
        pattern=r'(<nav class="site-nav"[\s\S]*?)(</nav>)'
        def update(m):
            before=re.sub(r'<a[^>]*>Блог</a>','',m[1])
            link=f'<a href="{home}blog/">Блог</a>'
            anchor=re.search(r'<a [^>]*>Фарма</a>',before)
            if anchor:before=before[:anchor.start()]+link+before[anchor.start():]
            else:before+=link
            return before+m[2]
        text=re.sub(pattern,update,text,count=1)
        text=re.sub(r'(<nav class="footer-links"[^>]*>)(?!<a[^>]*>Блог</a>)',lambda m:m[1]+f'<a href="{home}blog/">Блог</a>',text,count=1)
        if rel=='index.html' and 'assets/blog.css' not in text:text=text.replace('</head>',f'<link rel="stylesheet" href="./assets/blog.css?v={ASSET_VERSION}"></head>')
        path.write_text(text,encoding='utf8')

def build():
    records,state=read_archive()
    if not records:raise RuntimeError('Cannot build an empty blog')
    ordered=sorted(records.values(),key=lambda r:(r['source']['date'],r['source']['id']),reverse=True)
    add_navigation()
    source=MAIN.read_text(encoding='utf8')
    header=re.search(r'<header class="site-header">[\s\S]*?</header>',source)[0]
    header=header.replace('href="./blog/"','href="./blog/" aria-current="page"')
    footer=re.search(r'<footer class="footer">[\s\S]*?</footer>',source)[0]
    featured=next((r for r in ordered if r['source']['id']==GUIDES.get('featuredPostId',148) and guide_for(r['source'])),ordered[0])
    rendered=set()
    for page in range(1,math.ceil(len(ordered)/PAGE_SIZE)+1):rendered.add(topic_archive(ordered,None,page,header,footer,featured))
    for topic in TOPICS:
        subset=[r for r in ordered if topic in r['editorial']['tags']]
        for page in range(1,max(1,math.ceil(len(subset)/PAGE_SIZE))+1):rendered.add(topic_archive(subset,topic,page,header,footer))
    for record in ordered:rendered.add(article(record,ordered,header,footer))
    # Remove only old generated HTML pages inside this specific blog directory.
    for path in BLOG.rglob('index.html'):
        if path.relative_to(SITE).as_posix() not in rendered:path.unlink()
    referenced={im['path'] for r in ordered for im in r['source'].get('images',[])}
    for path in (SITE/'assets/blog').glob('*.webp'):
        if path.relative_to(SITE).as_posix() not in referenced:path.unlink()
    write_json(BLOG/'posts.json',{'schema':1,'channel':'tsarev_startup','posts':[post_meta(r) for r in ordered]})
    homeposts=[r for r in ordered if set(r['editorial']['tags'])-{'creative','notes'} and r['source']['text']][:3] or ordered[:3]
    latest=f'''{START}<section class="section blog-latest" id="blog" aria-labelledby="blog-latest-title"><div class="container"><div class="blog-latest-head"><h2 id="blog-latest-title">Последние заметки</h2><p>Про предпринимательство, продукты и решения. Из моего Telegram-канала.</p></div><div class="blog-grid">{''.join(card(r,'./') for r in homeposts)}</div><div class="blog-latest-link"><a class="button button-primary" href="./blog/">Все публикации</a></div></div></section>{END}'''
    if START in source:source=re.sub(re.escape(START)+r'[\s\S]*?'+re.escape(END),lambda _:latest,source)
    else:source=source.replace('<section class="section" id="story"',latest+'\n<section class="section" id="story"',1)
    MAIN.write_text(source,encoding='utf8')
    ns='http://www.sitemaps.org/schemas/sitemap/0.9';ET.register_namespace('',ns)
    sitemap=ET.Element('{'+ns+'}urlset')
    for url in ['', 'pharma/','medtech/','blog/',*[f'blog/{r["source"]["id"]}/' for r in ordered]]:
        entry=ET.SubElement(sitemap,'{'+ns+'}url');ET.SubElement(entry,'{'+ns+'}loc').text=ORIGIN+'/'+url
    (SITE/'sitemap.xml').write_bytes(ET.tostring(sitemap,encoding='utf-8',xml_declaration=True))
    (SITE/'robots.txt').write_text(f'User-agent: *\nAllow: /\nSitemap: {ORIGIN}/sitemap.xml\n',encoding='utf8')
    rss=ET.Element('rss',version='2.0');ch=ET.SubElement(rss,'channel')
    for key,value in [('title','Царёв про стартаперство'),('link',ORIGIN+'/blog/'),('description','Публикации Андрея Царёва'),('language','ru')]:ET.SubElement(ch,key).text=value
    from email.utils import format_datetime
    for r in ordered[:30]:
        s=r['source'];item=ET.SubElement(ch,'item')
        for key,value in [('title',plain_title(s)),('link',ORIGIN+f'/blog/{s["id"]}/'),('guid',s['url']),('pubDate',format_datetime(datetime.fromisoformat(s['date']))),('description',s['html'])]:ET.SubElement(item,key).text=value
    (BLOG/'feed.xml').write_bytes(ET.tostring(rss,encoding='utf8',xml_declaration=True))
    from seo_site import apply_seo
    apply_seo(records)
    print(json.dumps({'posts':len(ordered),'html_pages':len(rendered),'topics':len(TOPICS),'home_ids':[r['source']['id'] for r in homeposts]},ensure_ascii=False))

if __name__=='__main__':build()
