/* Third-party players are created only in response to a specific button click.
 * No storage, global "accept all", analytics, external thumbnail or preconnect.
 * This UI choice is not a substitute for the operator's legal obligations.
 */
(() => {
  'use strict';
  const sources = {
    seminar: 'https://vk.ru/video_ext.php?oid=-204334252&id=456239212&hd=3',
    mipt: 'https://vk.ru/video_ext.php?oid=-204334252&id=456239334&hd=3',
    startup: 'https://www.youtube.com/embed/hO4Xmx9GDcc?rel=0&playsinline=1'
  };
  document.querySelectorAll('[data-video-card]').forEach(card => {
    const button = card.querySelector('[data-load-video]');
    const player = card.querySelector('.video-player');
    const placeholder = card.querySelector('.video-placeholder');
    const stop = card.querySelector('[data-unload-video]');
    if (!button || !player || !placeholder || !stop || !sources[card.dataset.videoCard]) return;
    button.addEventListener('click', () => {
      if (player.querySelector('iframe')) return;
      const frame = document.createElement('iframe');
      frame.title = button.dataset.videoTitle;
      frame.width = '1280';
      frame.height = '720';
      frame.setAttribute('allow', 'encrypted-media; fullscreen; picture-in-picture');
      frame.setAttribute('allowfullscreen', '');
      // YouTube requires a client Referer (error 153 if suppressed). Only the
      // origin is sent cross-site; the page path and query are not disclosed.
      frame.referrerPolicy = 'strict-origin-when-cross-origin';
      frame.src = sources[card.dataset.videoCard];
      placeholder.hidden = true;
      player.appendChild(frame);
      stop.hidden = false;
      stop.focus({ preventScroll: true });
    });
    stop.addEventListener('click', () => {
      player.querySelector('iframe')?.remove();
      placeholder.hidden = false;
      stop.hidden = true;
      button.focus({ preventScroll: true });
    });
  });
})();
