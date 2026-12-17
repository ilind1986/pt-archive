<script>
  // "Has a card like X ever made a Pro Tour Top 8?" — every appearance of one card.
  import { fmtDate, loadCardText } from '../lib/data.js';
  import Mana from '../components/Mana.svelte';
  import DeckRows from '../components/DeckRows.svelte';
  import Notes from '../components/Notes.svelte';
  import { scopedCardDecks, isDay2 } from '../lib/scope.svelte.js';
  let { ix, id } = $props();
  const c = $derived(ix.cards[id]);
  let text = $state('');
  $effect(() => { const k = id; text = ''; loadCardText().then((t) => { if (k === id) text = t[k] ?? ''; }); });
  const hits = $derived((scopedCardDecks(ix)[id] ?? []).toSorted((a, b) => a.d.y - b.d.y || !!a.d.d2 - !!b.d.d2 || (a.d.pl ?? 9999) - (b.d.pl ?? 9999)));
  const where = $derived(isDay2() ? 'Day 2' : 'Top 8');
  const main = $derived(hits.filter((h) => !h.side));
  const years = $derived([...new Set(hits.map((h) => h.d.y))]);
  const wins = $derived(main.filter((h) => h.d.pl === 1 && !h.d.d2).length);
</script>

{#if !c}<p>This card hasn't appeared in any archived {isDay2() ? 'Day 2' : 'Top 8'} deck yet.</p>
{:else}
  <section class="card">
    {#if c.img}<img src={c.img} alt={c.n} width="488" height="680" />{/if}
    <div>
      <h1>{c.n} <Mana cost={c.m} /></h1>
      <p class="muted">{c.t}{c.pt ? ` · ${c.pt}` : ''}</p>
      <p class="text">{text}</p>
      <p class="small muted">First printed {c.first ? fmtDate(c.first) : 'unknown'}</p>
      <p class="big">
        In <b>{main.length}</b> {where} main {main.length === 1 ? 'deck' : 'decks'}{hits.length > main.length ? ` and ${hits.length - main.length} ${hits.length - main.length === 1 ? 'sideboard' : 'sideboards'}` : ''},
        across {years.length} {years.length === 1 ? 'year' : 'years'} ({years[0]}{years.length > 1 ? `–${years.at(-1)}` : ''}){wins ? `, including ${wins} winning ${wins === 1 ? 'deck' : 'decks'}` : ''}.
      </p>
      <Notes kind="cards" {id} />
    </div>
  </section>
  <DeckRows {ix} rows={hits.map((h) => h.d)} extra={{ label: 'Where', cell: (r) => (r.c.includes(id) ? 'Main' : 'Sideboard') }} />
{/if}

<style>
  .card { display: grid; grid-template-columns: 260px minmax(0, 1fr); gap: 32px; margin-bottom: 28px; }
  @media (max-width: 640px) { .card { grid-template-columns: 1fr; } .card img { max-width: 260px; } }
  img { width: 100%; height: auto; border-radius: 13px; box-shadow: var(--shadow); }
  h1 { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; }
  .text { white-space: pre-line; max-width: 60ch; }
  .big { font-size: 19px; }
</style>
