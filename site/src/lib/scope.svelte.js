// Which decks the site counts: the Top 8 (default) or everyone who made Day 2. Remembered between visits.
// Day 2 decks live in a separate file (day2-index.json) that is only fetched once someone switches.
import { loadDay2 } from './data.js';

const saved = typeof localStorage !== 'undefined' && localStorage.getItem('sw-scope') === 'day2';
export const scope = $state({ day2: saved, ready: false, loading: false });

export function setScope(day2) {
  scope.day2 = day2;
  try { localStorage.setItem('sw-scope', day2 ? 'day2' : 'top8'); } catch {}
  if (day2) ensureDay2();
}

export function ensureDay2() {
  if (scope.ready || scope.loading) return;
  scope.loading = true;
  loadDay2().then(() => { scope.ready = true; scope.loading = false; });
}
if (saved) ensureDay2();

// The decks (deck-index rows) and card -> decks map for the current scope. Reading scope here makes
// any $derived that calls these re-run when the scope changes or the Day 2 file arrives.
export const scopedDecks = (ix) => (scope.day2 && scope.ready ? ix.allDecks : ix.decks);
export const scopedCardDecks = (ix) => (scope.day2 && scope.ready ? ix.cardDecksAll : ix.cardDecks);
export const isDay2 = () => scope.day2 && scope.ready;
