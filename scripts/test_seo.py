"""Regression tests for canonical identity, source attribution and indexing."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from seo_site import canonical_url,attachment_only,schema_graph,metadata,Head,update_page

ORIGIN='https://example.test'

class Seo(unittest.TestCase):
    def test_canonical_comes_from_origin_not_the_github_project_path(self):
        self.assertEqual(canonical_url(ORIGIN,'index.html'),ORIGIN+'/')
        self.assertEqual(canonical_url(ORIGIN,'blog/208/index.html'),ORIGIN+'/blog/208/')
        with self.assertRaises(ValueError):canonical_url(ORIGIN,'../outside/index.html')

    def test_forwarded_text_does_not_acquire_the_site_owners_authorship(self):
        parsed=Head();parsed.h1='Чужой текст'
        source={'id':7,'text':'Исходный текст','date':'2026-12-01T12:00:00+00:00','url':'https://t.me/example/7','forwarded':'Forwarded from Другой автор','images':[]}
        graph=schema_graph(ORIGIN,'blog/7/index.html',{'title':'Публикация','description':'Текст'},parsed,{'source':source})
        article=next(n for n in graph['@graph'] if n['@type']=='BlogPosting')
        self.assertNotIn('author',article)
        self.assertEqual(article['creditText'],source['forwarded'])
        self.assertNotIn('dateModified',article)
        source['forwarded']=''
        graph=schema_graph(ORIGIN,'blog/7/index.html',{'title':'Публикация','description':'Текст'},parsed,{'source':source})
        article=next(n for n in graph['@graph'] if n['@type']=='BlogPosting')
        self.assertEqual(article['author']['@id'],ORIGIN+'/#person')
        self.assertEqual(article['author']['url'],ORIGIN+'/about/')

    def test_paginated_archives_have_their_own_titles_and_descriptions(self):
        parsed=Head();parsed.title='Блог — Андрей Царёв'
        first=metadata('blog/index.html',parsed)
        second=metadata('blog/page/2/index.html',parsed)
        self.assertNotEqual(first['title'],second['title'])
        self.assertNotEqual(first['description'],second['description'])

    def test_only_external_attachment_has_noindex_and_keeps_the_source_link(self):
        self.assertTrue(attachment_only({'text':'','images':[]}))
        self.assertFalse(attachment_only({'text':'Короткая мысль','images':[]}))
        self.assertFalse(attachment_only({'text':'','images':[{'path':'photo.webp'}]}))
        with TemporaryDirectory(prefix='.seo-test-',dir=Path(__file__).resolve().parents[1]) as temp:
            site=Path(temp);p=site/'blog/7/index.html';p.parent.mkdir(parents=True)
            original='<h1 class="blog-post-title">Публикация</h1><article>Дословный текст &amp; ссылка <a href="https://t.me/example/7">Оригинал</a></article>'
            p.write_text('<html><head><title>Пост</title></head><body>'+original+'</body></html>',encoding='utf8')
            record={'source':{'id':7,'date':'2026-12-01T12:00:00+00:00','url':'https://t.me/example/7','text':'','images':[],'forwarded':''}}
            with patch('seo_site.SITE',site):indexable,url=update_page(p,ORIGIN,{7:record})
            self.assertFalse(indexable)
            result=p.read_text(encoding='utf8')
            self.assertIn('noindex,follow',result)
            self.assertIn('<article>Дословный текст &amp; ссылка <a href="https://t.me/example/7">Оригинал</a></article>',result)
            parsed=Head();parsed.feed(result)
            self.assertEqual(len(parsed.ld),1)
            self.assertIn('Автор:',result)

if __name__=='__main__':unittest.main()
