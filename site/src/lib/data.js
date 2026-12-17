// Data URLs carry the build id, so a cached file from an earlier build is never mixed with this bundle.
const v = (url) => `${url}?v=${__BUILD__}`;
// Loads the exported archive data once and caches per-event files.
let indexPromise;
const eventCache = new Map();

export function loadIndex() {
  indexPromise ??= fetch(v('./data/index.json')).then((r) => {
    if (!r.ok) throw new Error(`index.json: ${r.status}`);
    return r.json();
  }).then(prepare);
  return indexPromise;
}

export function loadEvent(id) {
  if (!eventCache.has(id)) {
    eventCache.set(id, fetch(v(`./data/events/${encodeURIComponent(id)}.json`)).then((r) => {
      if (!r.ok) throw new Error(`event ${id}: ${r.status}`);
      return r.json();
    }).then(async (ev) => {
      // A tab opened before a deploy keeps the old card table but fetches new event files (the server
      // ignores ?v=): cards it has never seen would show as blank placeholders. Reload once to catch up.
      const ix = await loadIndex();
      const unknown = (ev.decks || []).some((d) => [...d.main, ...d.side].some(([, oid]) => oid && !ix.cards[oid]));
      if (unknown && sessionStorage.getItem('sw-reloaded') !== __BUILD__) {
        sessionStorage.setItem('sw-reloaded', __BUILD__);
        location.reload();
      }
      return ev;
    }));
  }
  return eventCache.get(id);
}

// The legal card pool of one event: shared card table (loaded once) + the event's usage numbers.
const IMG = 'https://cards.scryfall.io/normal/front/';
// Scryfall image URL from a dashless card id: front/<c0>/<c1>/<uuid>.jpg
export const imgUrl = (h) => h ? `${IMG}${h[0]}/${h[1]}/${h.slice(0, 8)}-${h.slice(8, 12)}-${h.slice(12, 16)}-${h.slice(16, 20)}-${h.slice(20)}.jpg` : null;
let poolCardsPromise;
const poolCache = new Map();
const json = (url) => fetch(v(url)).then((r) => {
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
});

export function loadPool(id) {
  poolCardsPromise ??= json('./data/pool-cards.json');
  if (!poolCache.has(id)) {
    poolCache.set(id, Promise.all([poolCardsPromise, json(`./data/pools/${encodeURIComponent(id)}.json`)]).then(([pc, pf]) =>
      pf.parts.map((part) => {
        const d2 = new Map((part.day2?.use ?? []).map(([r, ...u]) => [r, u]));
        return {
          ...part,
          cards: part.cards.map(([i, s, main = 0, side = 0, copies = 0], r) => {
            const [n, m, cmc, t, col, img] = pc[i];
            return { key: i, n, m, cmc, t, col, img: imgUrl(img), set: part.sets[s], main, side, copies, played: main + side > 0, d2: d2.get(r) ?? null };
          }),
        };
      })
    ));
  }
  return poolCache.get(id);
}

let textPromise;
export function loadCardText() {
  textPromise ??= json('./data/cards-text.json');
  return textPromise;
}

function prepare(ix) {
  // cards arrive as rows; decks refer to cards by row position
  const rows = ix.cards;
  ix._rows = rows;
  ix.cards = {};
  for (const [oid, n, m, c, t, pt, col, img, first] of rows) {
    ix.cards[oid] = { n, m, c, t, pt, col: col.split(''), img: img ? IMG + img : null, first };
  }
  for (const d of ix.decks) {
    d.c = d.c.map((i) => rows[i][0]);
    d.s = d.s.map((i) => rows[i][0]);
  }
  ix.eventById = Object.fromEntries(ix.events.map((e) => [e.id, e]));
  ix.playerById = Object.fromEntries(ix.players.map((p) => [p.id, p]));
  ix.oidByName = Object.fromEntries(Object.entries(ix.cards).map(([k, c]) => [c.n, k]));
  ix.years = [...new Set(ix.events.map((e) => e.year))].sort((a, b) => a - b);
  // card -> decks that played it (main or side)
  ix.cardDecks = {};
  for (const d of ix.decks) {
    for (const c of d.c) (ix.cardDecks[c] ??= []).push({ d, side: false });
    for (const c of d.s) if (!d.c.includes(c)) (ix.cardDecks[c] ??= []).push({ d, side: true });
  }
  return ix;
}

// Day 2 decks beyond the Top 8: their own card rows continue the index's numbering.
let day2Promise;
export function loadDay2() {
  day2Promise ??= Promise.all([loadIndex(), json('./data/day2-index.json')]).then(([ix, d2]) => {
    const rows = ix._rows.concat(d2.cards);
    for (const [oid, n, m, c, t, pt, col, img, first] of d2.cards) {
      ix.cards[oid] = { n, m, c, t, pt, col: col.split(''), img: img ? IMG + img : null, first };
      ix.oidByName[n] = oid;
    }
    for (const d of d2.decks) {
      d.c = d.c.map((i) => rows[i][0]);
      d.s = d.s.map((i) => rows[i][0]);
    }
    ix.day2Decks = d2.decks;
    ix.allDecks = ix.decks.concat(d2.decks);
    ix.cardDecksAll = Object.fromEntries(Object.entries(ix.cardDecks).map(([k, v]) => [k, [...v]]));
    for (const d of d2.decks) {
      for (const c of d.c) (ix.cardDecksAll[c] ??= []).push({ d, side: false });
      for (const c of d.s) if (!d.c.includes(c)) (ix.cardDecksAll[c] ??= []).push({ d, side: true });
    }
    return ix;
  });
  return day2Promise;
}

const day2EventCache = new Map();
export function loadEventDay2(id) {
  if (!day2EventCache.has(id)) day2EventCache.set(id, json(`./data/events/${encodeURIComponent(id)}.day2.json`));
  return day2EventCache.get(id);
}

// facts computed at build time (scripts/build_trivia.py): one small file, fetched the first time a page shows notes
let notesPromise;
export const loadNotes = () => (notesPromise ??= json('./data/notes.json'));
let almanacPromise;
export const loadAlmanac = () => (almanacPromise ??= json('./data/almanac.json'));

// a deck-index row's page: Top 8 decks by position in the event file, Day 2 decks in the event's Day 2 file
export const deckPath = (r) => `event/${r.e}/${r.d2 ? 'day2' : 'deck'}/${r.i}`;

export const FAMILIES = ['aggro', 'tempo', 'midrange', 'control', 'ramp', 'combo', 'prison'];
export const TYPES = { standard: 'Standard', extended: 'Extended', modern: 'Modern', pioneer: 'Pioneer', legacy: 'Legacy', vintage: 'Vintage', block: 'Block', limited: 'Limited', arena: 'Arena' };

export const fmtDate = (iso) =>
  new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });

export const ordinal = (n) => n + (['th', 'st', 'nd', 'rd'][(n % 100 >> 3) ^ 1 && n % 10] || 'th');

export const small = (url) => url && url.replace('/normal/', '/small/');
