#!/usr/bin/env python3
"""Check the built site against its real canonical origin and content sources."""
from pathlib import Path
from html.parser import HTMLParser
from collections import defaultdict
import json,re,xml.etree.ElementTree as ET
from seo_site import SITE,Head,canonical_url,attachment_only
from blog_source import read_archive

class Canonical(HTMLParser):
    def __init__(self):super().__init__();self.values=[]
    def handle_starttag(self,tag,attrs):
        a=dict(attrs)
        if tag=='link' and a.get('rel')=='canonical':self.values.append(a.get('href'))

def check():
    origin='https://'+(SITE/'CNAME').read_text(encoding='utf8').strip()
    records,_=read_archive();issues=[];titles=defaultdict(list);expected=set();pages=list(SITE.rglob('index.html'))
    for p in pages:
        relative=p.relative_to(SITE).as_posix();text=p.read_text(encoding='utf8')
        h=Head();h.feed(text);c=Canonical();c.feed(text);url=canonical_url(origin,relative)
        if c.values!=[url]:issues.append(f'{relative}: canonical mismatch {c.values}')
        if h.meta.get('og:url')!=url:issues.append(f'{relative}: og:url mismatch')
        if not h.meta.get('description'):issues.append(f'{relative}: empty description')
        if not h.ld:issues.append(f'{relative}: missing structured data')
        match=re.fullmatch(r'blog/(\d+)/index.html',relative)
        record=records.get(int(match[1])) if match else None
        noindex='noindex' in h.meta.get('robots','')
        if record and attachment_only(record['source']) and not noindex:issues.append(f'{relative}: empty attachment is indexable')
        if not noindex:expected.add(url);titles[h.title].append(relative)
        for schema in h.ld:
            if 'https://tsarev2709.github.io/iptsarev/' in json.dumps(schema):issues.append(f'{relative}: stale schema origin')
            for node in schema.get('@graph',[]):
                if node.get('@type')=='BlogPosting' and record:
                    if record['source'].get('forwarded') and node.get('author'):issues.append(f'{relative}: false forwarded authorship')
                    if not record['source'].get('forwarded') and node.get('author',{}).get('url')!=origin+'/about/':issues.append(f'{relative}: author profile is not linked')
    for title,paths in titles.items():
        if len(paths)>1:issues.append(f'Duplicate indexable title: {title}: {paths}')
    urls=[e.text for e in ET.parse(SITE/'sitemap.xml').getroot().iter('{http://www.sitemaps.org/schemas/sitemap/0.9}loc')]
    if set(urls)!=expected or len(set(urls))!=len(urls):issues.append(f'Sitemap differs from indexable pages: missing={expected-set(urls)}, extra={set(urls)-expected}')
    if 'Sitemap: '+origin+'/sitemap.xml' not in (SITE/'robots.txt').read_text(encoding='utf8'):issues.append('robots.txt sitemap origin mismatch')
    for rel in ['about/index.html','mentoring/index.html']:
        if canonical_url(origin,rel) not in expected:issues.append(f'Missing core page: {rel}')
    if issues:raise SystemExit('\n'.join(issues))
    print(f'SEO checked: {len(pages)} pages, {len(expected)} indexable URLs, canonical identity, attribution and sitemap')

if __name__=='__main__':check()
