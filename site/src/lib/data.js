// Loads the exported archive data once and caches per-event files.
let indexPromise;
const eventCache = new Map();

export function loadIndex() {
  indexPromise ??= fetch('./data/index.json').then((r) => {
    if (!r.ok) throw new Error(`index.json: ${r.status}`);
    return r.json();
  }).then(prepare);
  return indexPromise;
}

export function loadEvent(id) {
  if (!eventCache.has(id)) {
    eventCache.set(id, fetch(`./data/events/${encodeURIComponent(id)}.json`).then((r) => {
      if (!r.ok) throw new Error(`event ${id}: ${r.status}`);
      return r.json();
    }));
  }
  return eventCache.get(id);
}

// The legal card pool of one event: shared card table (loaded once) + the event's usage numbers.
const IMG = 'https://cards.scryfall.io/normal/front/';
let poolCardsPromise;
const poolCache = new Map();
const json = (url) => fetch(url).then((r) => {
  if (!r.ok) throw new Error(`${url}: ${r.status}`);
  return r.json();
});

export function loadPool(id) {
  poolCardsPromise ??= json('./data/pool-cards.json');
  if (!poolCache.has(id)) {
    poolCache.set(id, Promise.all([poolCardsPromise, json(`./data/pools/${encodeURIComponent(id)}.json`)]).then(([pc, pf]) =>
      pf.parts.map((part) => ({
        ...part,
        cards: part.cards.map(([i, s, main, side, copies]) => {
          const [oid, n, m, cmc, t, col, img] = pc[i];
          return { oid, n, m, cmc, t, col, img: img ? IMG + img : null, set: part.sets[s], main, side, copies, played: main + side > 0 };
        }),
      }))
    ));
  }
  return poolCache.get(id);
}

function prepare(ix) {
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

export const FAMILIES = ['aggro', 'tempo', 'midrange', 'control', 'combo', 'prison'];
export const TYPES = { standard: 'Standard', extended: 'Extended', block: 'Block', limited: 'Limited', vintage: 'Vintage' };

export const fmtDate = (iso) =>
  new Date(iso + 'T12:00:00').toLocaleDateString('en-GB', { day: 'numeric', month: 'short', year: 'numeric' });

export const ordinal = (n) => n + (['th', 'st', 'nd', 'rd'][(n % 100 >> 3) ^ 1 && n % 10] || 'th');

export const small = (url) => url && url.replace('/normal/', '/small/');
