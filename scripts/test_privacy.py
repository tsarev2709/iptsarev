"""Prevent unattended external media and restoration of removed profile links."""
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
import unittest

from seo_site import footer_links, CONFIG
from legal_site import PRIVACY, CONSULTATIONS

SITE = Path(__file__).resolve().parents[1] / 'site'


class Resources(HTMLParser):
    def __init__(self):
        super().__init__()
        self.requests = []

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in ('img', 'script', 'iframe', 'video', 'audio', 'source') and a.get('src'):
            self.requests.append(a['src'])
        if tag == 'link' and a.get('rel') in ('stylesheet', 'preload', 'preconnect', 'dns-prefetch'):
            self.requests.append(a.get('href', ''))


class Privacy(unittest.TestCase):
    def test_built_pages_do_not_connect_to_external_media_or_trackers(self):
        for path in SITE.rglob('index.html'):
            with self.subTest(page=path.relative_to(SITE)):
                parser = Resources(); parser.feed(path.read_text(encoding='utf8'))
                external = [u for u in parser.requests if u.startswith('//') or
                            (urlsplit(u).scheme in ('https', 'http') and
                             urlsplit(u).hostname != 'andreytsarev.ru')]
                self.assertEqual(external, [])

    def test_owner_instagram_profile_is_removed_from_identity_and_templates(self):
        self.assertFalse(any('instagram.com' in u for u in CONFIG['person']['sameAs']))
        for relative in ('index.html', 'about/index.html', 'mentoring/index.html'):
            self.assertNotIn('instagram.com/tsarev2709', (SITE/relative).read_text(encoding='utf8'))

    def test_nested_legal_footer_is_idempotent_and_keeps_blog_first(self):
        original = '<nav class="footer-links"><a href="../../blog/">Блог</a></nav>'
        once = footer_links(original, '../../')
        self.assertEqual(once, footer_links(once, '../../'))
        self.assertTrue(once.startswith(original[:-6]))
        self.assertEqual(once.count('href="../../privacy/"'), 1)
        self.assertEqual(once.count('href="../../consultations/"'), 1)

    def test_public_information_does_not_invent_registration_or_blanket_consent(self):
        self.assertIn('физическое лицо', PRIVACY)
        self.assertIn('GitHub', PRIVACY)
        self.assertIn('tsarev@phystech.edu', PRIVACY)
        self.assertNotIn('Продолжая использовать', PRIVACY)
        self.assertIn('согласуем', CONSULTATIONS)


if __name__ == '__main__':
    unittest.main()
