// Minimal hash router: #/, #/year/1998, #/event/<id>, #/event/<id>/deck/<i>,
// #/player/<id>, #/card/<oid>, #/decks?..., #/search?q=...
function parse() {
  const raw = location.hash.replace(/^#\/?/, '');
  const [path, qs = ''] = raw.split('?');
  return { parts: path.split('/').filter(Boolean).map(decodeURIComponent), query: new URLSearchParams(qs) };
}

export const route = $state(parse());

window.addEventListener('hashchange', () => {
  const before = route.parts.slice(0, 2).join('/');
  Object.assign(route, parse());
  // scroll to top only when the page changes, not when a drawer (deck) opens over it
  if (route.parts.slice(0, 2).join('/') !== before) window.scrollTo({ top: 0 });
});

export function go(path) {
  location.hash = '#/' + path;
}

export const href = (path) => '#/' + path;
