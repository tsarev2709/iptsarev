/* Test the actual player initializer without loading any external provider. */
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const vm = require('node:vm');
let created = [];
function control() {
  return { hidden: false, handlers: {}, dataset: { videoTitle: 'Запись' },
    addEventListener(type, fn) { this.handlers[type] = fn; },
    focus() { this.focused = true; } };
}
function card(key) {
  const button = control(), stop = control(), placeholder = control();
  stop.hidden = true;
  const player = { frame: null, querySelector() { return this.frame; },
    appendChild(frame) { this.frame = frame; frame.remove = () => { this.frame = null; }; } };
  const lookup = { '[data-load-video]': button, '[data-unload-video]': stop,
    '.video-player': player, '.video-placeholder': placeholder };
  return { dataset: { videoCard: key }, button, stop, player, placeholder,
    querySelector(selector) { return lookup[selector]; } };
}
const cards = ['seminar', 'mipt', 'startup', 'unknown'].map(card);
const document = { querySelectorAll: () => cards, createElement(tag) {
  const el = { tag, attributes: {}, setAttribute(k, v) { this.attributes[k] = v; } };
  created.push(el); return el;
} };
vm.runInNewContext(fs.readFileSync(path.join(__dirname, '../site/assets/videos.js'), 'utf8'), { document });
assert.equal(created.length, 0, 'No player is created during initialization');
for (const c of cards.slice(0, 3)) {
  c.button.handlers.click();
  assert.equal(c.player.frame.tag, 'iframe');
  assert.equal(c.player.frame.referrerPolicy, 'strict-origin-when-cross-origin');
  assert(!c.player.frame.attributes.allow.includes('autoplay'));
  assert.equal(c.placeholder.hidden, true);
  const n = created.length;
  c.button.handlers.click();
  assert.equal(created.length, n, 'Repeated clicks do not add players');
  c.stop.handlers.click();
  assert.equal(c.player.frame, null);
  assert.equal(c.placeholder.hidden, false);
  assert.equal(c.stop.hidden, true);
  assert(c.button.focused);
}
assert(!cards[3].button.handlers.click, 'An unknown provider is not initialized');
assert.equal(created.length, 3);
console.log('Verified: no iframe before action, three independent players, unload and keyboard focus.');
