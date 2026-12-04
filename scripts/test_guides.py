"""Keep editorial additions separate from source posts and valid after sync."""
from contextlib import redirect_stdout
from hashlib import sha256
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest

import blog_guides
import build_blog
from seo_site import Head, schema_graph


class Guides(unittest.TestCase):
    def setUp(self):
        self.source = {'id': 777, 'text': 'Исходная заметка\nТочный текст',
                       'html': '<b>Исходная заметка</b><br><br>Точный текст &amp; <a href="https://example.test/source">ссылка</a>',
                       'date': '2025-01-01T12:00:00+00:00', 'url': 'https://t.me/test/777',
                       'forwarded': '', 'images': [], 'media_types': []}
        self.guide = {'sourceFingerprint': sha256(self.source['text'].encode('utf8')).hexdigest(),
                      'title': 'Новый заголовок', 'description': 'Короткое описание',
                      'summary': 'Новый вывод <без HTML>', 'steps': ['Первый шаг'],
                      'updatedOn': '2026-12-04', 'boundary': 'Пределы примера',
                      'consultationTitle': 'Разберём вместе', 'consultation': 'Контекст встречи',
                      'relatedIds': []}
        self.record = {'source': self.source, 'editorial': {'tags': ['business']}}
        self.patch = patch.object(blog_guides, 'GUIDES', {'posts': {'777': self.guide}})
        self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_changed_or_forwarded_source_does_not_keep_old_editorial_claims(self):
        self.assertIsNotNone(blog_guides.guide_for(self.source))
        self.source['text'] += '\nПравка из Telegram'
        self.assertIsNone(blog_guides.guide_for(self.source))
        self.source['text'] = 'Исходная заметка\nТочный текст'
        self.source['forwarded'] = 'Другой автор'
        self.assertIsNone(blog_guides.guide_for(self.source))
        self.assertEqual(blog_guides.guide_blocks(self.source), ('', ''))

    def test_render_keeps_original_body_and_publication_date(self):
        with TemporaryDirectory(prefix='.guide-test-', dir=Path(__file__).resolve().parents[1]) as temp:
            site = Path(temp)
            with patch.object(build_blog, 'SITE', site):
                relative = build_blog.article(self.record, [self.record], '<header></header>', '<footer></footer>')
            result = (site / relative).read_text(encoding='utf8')
        self.assertIn('<div class="blog-post-copy">Точный текст &amp; <a href="https://example.test/source">ссылка</a></div>', result)
        self.assertIn('datetime="2025-01-01T12:00:00+00:00"', result)
        self.assertIn('datetime="2026-12-04"', result)
        self.assertIn('Дополнение на сайте', result)
        self.assertIn('Новый вывод &lt;без HTML&gt;', result)
        self.assertIn('id="original-post"', result)
        parsed = Head(); parsed.feed(result)
        graph = schema_graph('https://example.test', relative, {'title': 'Заголовок', 'description': 'Описание'}, parsed, self.record)
        article = next(node for node in graph['@graph'] if node['@type'] == 'BlogPosting')
        self.assertEqual(article['datePublished'], self.source['date'])
        self.assertEqual(article['dateModified'], '2026-12-04')

    def test_freshness_is_removed_when_source_no_longer_matches(self):
        self.source['text'] += ' Изменено'
        parsed = Head(); parsed.h1 = 'Исходная заметка'
        graph = schema_graph('https://example.test', 'blog/777/index.html', {'title': 'Заголовок', 'description': 'Описание'}, parsed, self.record)
        article = next(node for node in graph['@graph'] if node['@type'] == 'BlogPosting')
        self.assertNotIn('dateModified', article)
        self.assertEqual(build_blog.post_meta(self.record)['title'], 'Исходная заметка')


if __name__ == '__main__':
    unittest.main()
