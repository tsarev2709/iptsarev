"""Editorial additions to selected original posts, tied to the exact source text."""
from datetime import date
from hashlib import sha256
from html import escape
import json
from blog_source import ROOT

PATH = ROOT / 'content/blog-guides.json'
GUIDES = json.loads(PATH.read_text(encoding='utf8')) if PATH.exists() else {'posts': {}}


def guide_for(source):
    if source.get('forwarded'):
        return None
    guide = GUIDES.get('posts', {}).get(str(source.get('id')))
    if not guide:
        return None
    fingerprint = sha256(source.get('text', '').encode('utf8')).hexdigest()
    if fingerprint != guide.get('sourceFingerprint'):
        return None
    date.fromisoformat(guide['updatedOn'])
    return guide


def guide_title(source, fallback):
    guide = guide_for(source)
    return guide['title'] if guide else fallback


def photo_description(source):
    images = source.get('images') or []
    if len(images) != 1 or source.get('forwarded'):
        return ''
    return GUIDES.get('pictures', {}).get(images[0]['path'], '')


def guide_excerpt(source, fallback, limit=230):
    guide = guide_for(source)
    text = guide['description'] if guide else photo_description(source) or fallback
    return text if len(text) <= limit else text[:limit].rsplit(' ', 1)[0] + '…'


def guide_search_text(source):
    guide = guide_for(source)
    if not guide:
        return (source.get('text', '') + (' ' + photo_description(source) if photo_description(source) else '')).casefold()
    return '\n'.join([source['text'], guide['title'], guide['summary'], guide.get('example', ''), *guide['steps']]).casefold()


def guide_blocks(source):
    guide = guide_for(source)
    if not guide:
        return '', ''
    updated = date.fromisoformat(guide['updatedOn'])
    months = ['января', 'февраля', 'марта', 'апреля', 'мая', 'июня',
              'июля', 'августа', 'сентября', 'октября', 'ноября', 'декабря']
    stamp = f'{updated.day} {months[updated.month - 1]} {updated.year}'
    summary = f'''<section class="guide-summary" aria-labelledby="guide-summary-title"><p class="guide-updated">Дополнение на сайте · <time datetime="{guide['updatedOn']}">{stamp}</time></p><h2 id="guide-summary-title">Коротко</h2><p>{escape(guide['summary'])}</p><nav class="guide-jumps" aria-label="Разделы материала"><a href="#original-post">Исходная заметка</a><a href="#try-next">Что можно попробовать</a></nav></section><h2 class="guide-original-title" id="original-post">Заметка из Telegram</h2>'''
    steps = ''.join(f'<li>{escape(step)}</li>' for step in guide['steps'])
    example = ''
    if guide.get('example'):
        example = f'<div class="guide-example"><h3>{escape(guide["exampleTitle"])}</h3><p>{escape(guide["example"])}</p></div>'
    practice = f'''<section class="guide-practice" aria-labelledby="try-next"><h2 id="try-next">Что можно попробовать в своём проекте</h2>{example}<ol>{steps}</ol><p class="guide-boundary">{escape(guide['boundary'])}</p><div class="guide-consultation"><h3>{escape(guide['consultationTitle'])}</h3><p>{escape(guide['consultation'])}</p><a href="../../mentoring/#tasks">Как устроено менторство</a></div></section>'''
    return summary, practice
