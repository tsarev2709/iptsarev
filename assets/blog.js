/* Progressive enhancement: the archive and topic pages remain readable without JS. */
(() => {
  'use strict';
  const root = document.querySelector('[data-blog-catalog]');
  if (!root) return;
  const search = root.querySelector('[data-blog-search]');
  const grid = root.querySelector('[data-blog-grid]');
  const status = root.querySelector('[data-blog-status]');
  const more = root.querySelector('[data-blog-more]');
  const pagination = root.querySelector('[data-blog-pagination]');
  const featured = root.querySelector('[data-blog-featured]');
  const chips = Array.from(root.querySelectorAll('[data-blog-topic]'));
  const base = new URL(root.dataset.blogBase, location.href);
  const params = new URLSearchParams(location.search);
  let topic = params.get('topic') || root.dataset.topic || '';
  let query = params.get('q') || '';
  const pageSize = 12;
  let start = (Number(root.dataset.page || 1) - 1) * pageSize;
  let limit = pageSize;
  let posts = null;
  let controller;
  search.value = query;
  function node(tag, cls, text) {
    const el = document.createElement(tag);
    if (cls) el.className = cls;
    if (text) el.textContent = text;
    return el;
  }
  function postURL(post) { return new URL(`${post.id}/`, base).href; }
  function card(post) {
    const article = node('article', 'blog-card');
    if (post.image) {
      const a = node('a', 'blog-card-image'); a.href = postURL(post); a.tabIndex = -1; a.setAttribute('aria-hidden', 'true');
      const img = document.createElement('img');
      img.src = new URL(post.image.path, new URL('../', base)).href;
      img.alt = ''; img.loading = 'lazy'; img.width = post.image.width; img.height = post.image.height;
      a.append(img); article.append(a);
    }
    const meta = node('div', 'blog-card-meta');
    const time = node('time', '', new Intl.DateTimeFormat('ru-RU', {day:'numeric',month:'long',year:'numeric',timeZone:'Europe/Moscow'}).format(new Date(post.date)));
    time.dateTime = post.date; meta.append(time); article.append(meta);
    const tags = node('div', 'blog-card-topics');
    post.topics.forEach(t => tags.append(node('span', 'blog-card-topic', t.label)));
    article.append(tags);
    const h3 = node('h3'); const title = node('a', '', post.title); title.href = postURL(post); h3.append(title); article.append(h3);
    if (post.excerpt) article.append(node('p', '', post.excerpt));
    const read = node('a', 'blog-read', 'Читать на сайте'); read.href = postURL(post); article.append(read);
    return article;
  }
  function plural(n) {
    const mod = n % 100;
    if (mod >= 11 && mod <= 14) return 'публикаций';
    return n % 10 === 1 ? 'публикация' : n % 10 >= 2 && n % 10 <= 4 ? 'публикации' : 'публикаций';
  }
  function normalizeSearch(value) {
    return value.toLocaleLowerCase('ru-RU').replace(/ё/g, 'е').replace(/[^\p{L}\p{N}]+/gu, ' ').trim();
  }
  function render() {
    if (!posts) return;
    const needle = normalizeSearch(query);
    const filtered = posts.filter(p => (!topic || p.topics.some(t => t.id === topic)) && (!needle || normalizeSearch(p.searchText).includes(needle)));
    if (start >= filtered.length) start = 0;
    grid.replaceChildren(...filtered.slice(start, start + limit).map(card));
    if (!filtered.length) grid.append(node('p', 'blog-empty', 'Таких постов не нашлось. Попробуй другую тему или слово.'));
    status.textContent = `${filtered.length} ${plural(filtered.length)}`;
    chips.forEach(c => c.setAttribute('aria-current', String(c.dataset.blogTopic === topic)));
    more.hidden = start + limit >= filtered.length;
    pagination.hidden = !!needle || topic !== (root.dataset.topic || '') || start !== (Number(root.dataset.page || 1) - 1) * pageSize || limit > pageSize;
    if (featured) featured.hidden = !!topic || !!needle || start > 0;
  }
  function updateURL() {
    const next = new URL(base);
    if (topic) next.searchParams.set('topic', topic); else next.searchParams.delete('topic');
    if (query) next.searchParams.set('q', query); else next.searchParams.delete('q');
    history.replaceState(null, '', next);
  }
  async function load() {
    try {
      const response = await fetch(new URL('posts.json', base), {cache:'no-cache'});
      if (!response.ok) throw new Error('Archive unavailable');
      const data = await response.json(); posts = data.posts;
      render();
    } catch {
      // Static HTML, original Telegram links and ordinary pagination remain available.
      if (query) status.textContent = 'Поиск сейчас недоступен. Публикации можно читать ниже.';
    }
  }
  search.addEventListener('input', () => {
    clearTimeout(controller);
    controller = setTimeout(() => {query = search.value; start = 0; limit = pageSize; updateURL(); render();}, 140);
  });
  chips.forEach(chip => chip.addEventListener('click', event => {
    if (!posts || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
    event.preventDefault(); topic = chip.dataset.blogTopic; start = 0; limit = pageSize; updateURL(); render();
  }));
  more.addEventListener('click', () => {limit += pageSize; render();});
  load();
})();
