// The Ko-fi tip panel, opened on the page. Ko-fi's script loads on the first click only, so visitors who never tip
// never load it. Its own floating button stays hidden (app.css); our links press it. Without the script (blocked,
// offline), the links fall back to the Ko-fi page itself.
import { KOFI } from './site.js';

const SRC = 'https://storage.ko-fi.com/cdn/scripts/overlay-widget.js';
let ready = null;

function load() {
  ready ??= new Promise((ok, fail) => {
    const s = document.createElement('script');
    s.src = SRC;
    s.async = true;
    s.onload = () => {
      try {
        window.kofiWidgetOverlay.draw('ilind1986', {
          'type': 'floating-chat',
          'floating-chat.donateButton.text': 'Buy me a coffee',
          'floating-chat.donateButton.background-color': '#00b9fe',
          'floating-chat.donateButton.text-color': '#fff',
        });
        ok();
      } catch (e) { fail(e); }
    };
    s.onerror = fail;
    document.head.appendChild(s);
  }).catch((e) => { ready = null; throw e; });
  return ready;
}

// Ko-fi draws a desktop and a phone version of its button; press whichever it is showing
async function press() {
  for (let i = 0; i < 60; i++) {
    for (const [wrap, frame] of [['.floatingchat-container-wrap', 'iframe.floatingchat-container'],
                                 ['.floatingchat-container-wrap-mobi', 'iframe.floatingchat-container-mobi']]) {
      const w = document.querySelector(wrap);
      const btn = w && getComputedStyle(w).display !== 'none'
        && document.querySelector(frame)?.contentDocument?.querySelector('.floatingchat-donate-button');
      if (btn) { btn.click(); return; }
    }
    await new Promise((r) => setTimeout(r, 100));
  }
  throw new Error('Ko-fi button not found');
}

// onclick for any Ko-fi link: a plain click opens (or closes) the panel; a new-tab click still opens Ko-fi's page
export function tip(e) {
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
  e.preventDefault();
  load().then(press).catch(() => window.open(KOFI, '_blank', 'noopener'));
}
