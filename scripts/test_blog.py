"""Boundary tests: unsafe HTML, public-feed parsing, data loss and tag assignment."""
import copy,unittest
from unittest.mock import patch
from blog_source import parse_page,sanitize,text_fingerprint
from blog_tags import assign_tags
import sync_blog
from build_blog import body_without_title,plain_title

def source(ident,text='Пост',date='2026-11-20T12:00:00+00:00'):
    return {'id':ident,'date':date,'url':f'https://t.me/tsarev_startup/{ident}','text':text,'html':text,'media_types':[],'photo_urls':[],'forwarded':'','images':[]}

class PublicFeed(unittest.TestCase):
    def test_keeps_formatting_and_links_but_removes_active_content(self):
        html='''<div class="tgme_widget_message" data-post="tsarev_startup/211"><div class="tgme_widget_message_text"><b>Заголовок</b><br>Привет <a href="https://example.com" onclick="bad()">мир</a><script>bad()</script><a href="javascript:bad()">плохо</a></div><time datetime="2026-12-03T12:00:00+00:00"></time></div>'''
        messages,seen=parse_page(html)
        self.assertEqual(seen,{211})
        rich=messages[211]['html']
        self.assertIn('<b>Заголовок</b><br>',rich)
        self.assertIn('href="https://example.com"',rich)
        for invalid in ['<script','onclick','javascript:']:self.assertNotIn(invalid,rich)
    def test_ignores_other_channels_and_undated_album_children(self):
        html='''<div class="tgme_widget_message" data-post="another/5"><time datetime="2026-12-03T12:00:00+00:00"></time></div><div class="tgme_widget_message" data-post="tsarev_startup/211"><a class="tgme_widget_message_photo_wrap" style="background-image:url('https://cdn4.telesco.pe/file/a.jpg')"></a><time datetime="2026-12-03T12:00:00+00:00"></time></div><div class="tgme_widget_message" data-post="tsarev_startup/212"></div>'''
        messages,seen=parse_page(html)
        self.assertEqual(set(messages),{211});self.assertEqual(seen,{211,212})
        self.assertEqual(messages[211]['media_types'],['photo'])
        self.assertEqual(messages[211]['photo_urls'],['https://cdn4.telesco.pe/file/a.jpg'])
    def test_private_or_failed_page_is_not_an_empty_archive(self):
        with self.assertRaises(ValueError):parse_page('<html>Unavailable</html>')
    def test_unsafe_embeds_never_survive(self):
        result=sanitize('<iframe src="x">bad</iframe><img src=x onerror=bad()><pre>hello &lt;world&gt;</pre>')
        self.assertEqual(result,'<pre>hello &lt;world&gt;</pre>')
    def test_long_opening_sentence_is_not_lost_when_card_title_is_shortened(self):
        first='Очень длинная первая строка публикации '*8
        s=source(44,first+'\n\nПродолжение')
        s['html']=first+'<br><br>Продолжение'
        self.assertLess(len(plain_title(s)),len(first))
        self.assertIn(first,body_without_title(s))
    def test_balanced_headline_moves_to_h1_and_formatting_remains(self):
        s=source(44,'Заголовок\n\nДальше важное')
        s['html']='<b>Заголовок</b><br><br>Дальше <i>важное</i>'
        self.assertEqual(body_without_title(s),'Дальше <i>важное</i>')

class Tags(unittest.TestCase):
    def test_new_post_needs_no_hashtags(self):
        records={900:{'source':source(900,'Как использовать ChatGPT\nПромпты, нейросети и ИИ помогают в работе.'),'editorial':{}}}
        count,method=assign_tags(records,offline=True)
        self.assertEqual(count,1);self.assertIn('ai',records[900]['editorial']['tags'])
        self.assertNotIn('#',records[900]['source']['text'])
    def test_tag_decisions_are_cached_and_edits_invalidate_them(self):
        records={900:{'source':source(900,'Продажи в B2B\nКлиенты, воронки и сделки.'),'editorial':{}}}
        assign_tags(records,offline=True)
        self.assertEqual(assign_tags(records,offline=True)[0],0)
        old=records[900]['editorial']['text_fingerprint']
        records[900]['source']['text']='Релиз музыкального альбома\nМузыка и песни.'
        self.assertEqual(assign_tags(records,offline=True)[0],1)
        self.assertNotEqual(old,records[900]['editorial']['text_fingerprint'])
        self.assertIn('creative',records[900]['editorial']['tags'])

class Synchronization(unittest.TestCase):
    def test_network_failure_does_not_save_or_empty_archive(self):
        records={10:{'source':source(10),'editorial':{}}}
        with patch.object(sync_blog,'read_archive',return_value=(records,{'archive_complete':True})),patch.object(sync_blog,'fetch_page',side_effect=RuntimeError('offline')),patch.object(sync_blog,'save_archive') as save:
            with self.assertRaises(RuntimeError):sync_blog.sync()
            save.assert_not_called();self.assertIn(10,records)
    def test_deletion_requires_two_successful_covered_checks(self):
        records={i:{'source':source(i),'editorial':{}} for i in [1,2,3]}
        state={'archive_complete':True}
        page=({1:source(1),3:source(3)},{1,3})
        saved=[]
        def save(r,s):saved.append((copy.deepcopy(r),copy.deepcopy(s)))
        with patch.object(sync_blog,'read_archive',side_effect=lambda:(copy.deepcopy(records),copy.deepcopy(state))),patch.object(sync_blog,'fetch_page',return_value=page),patch.object(sync_blog,'cache_photos',side_effect=lambda s,o:s),patch.object(sync_blog,'assign_tags',return_value=(0,'cached')),patch.object(sync_blog,'save_archive',side_effect=save):
            sync_blog.sync();self.assertIn(2,saved[-1][0])
            records,state=saved[-1]
            sync_blog.sync();self.assertNotIn(2,saved[-1][0])

if __name__=='__main__':unittest.main()
