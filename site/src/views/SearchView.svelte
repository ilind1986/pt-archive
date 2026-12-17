<script>
  import { href } from '../lib/router.svelte.js';
  import { fmtDate } from '../lib/data.js';
  import CardName from '../components/CardName.svelte';
  import DeckRows from '../components/DeckRows.svelte';
  import { scopedDecks, scopedCardDecks } from '../lib/scope.svelte.js';
  let { ix, q } = $props();
  const s = $derived(q.toLowerCase().trim());
  const has = (t) => (t ?? '').toLowerCase().includes(s);
  const cards = $derived(Object.entries(ix.cards).filter(([, c]) => has(c.n)).sort((a, b) => (scopedCardDecks(ix)[b[0]]?.length ?? 0) - (scopedCardDecks(ix)[a[0]]?.length ?? 0)).slice(0, 30));
  const players = $derived(ix.players.filter((p) => has(p.name) || p.aliases.some(has)).slice(0, 30));
  const events = $derived(ix.events.filter((e) => has(e.name) || has(e.location) || String(e.year) === s));
  const decks = $derived(scopedDecks(ix).filter((d) => has(d.a)).slice(0, 50));
</script>

<h1>“{q}”</h1>
{#if !cards.length && !players.length && !events.length && !decks.length}
  <p class="muted">Nothing in the archive matches. </p>
{/if}

<div class="grid2">
  {#if cards.length}
    <div class="panel"><h2>Cards</h2>
      <ul>{#each cards as [oid, c] (oid)}<li><CardName {ix} {oid} name={c.n} /><span class="muted small">{scopedCardDecks(ix)[oid]?.length ?? 0} decks</span></li>{/each}</ul>
    </div>
  {/if}
  {#if players.length}
    <div class="panel"><h2>Players</h2>
      <ul>{#each players as p (p.id)}<li><a href={href('player/' + p.id)}>{p.name}</a><span class="muted small">{p.top8s.length} Top 8s</span></li>{/each}</ul>
    </div>
  {/if}
  {#if events.length}
    <div class="panel"><h2>Events</h2>
      <ul>{#each events as e (e.id)}<li><a href={href(e.covered ? 'event/' + e.id : 'year/' + e.year)}>{e.name}</a><span class="muted small">{fmtDate(e.date)}</span></li>{/each}</ul>
    </div>
  {/if}
</div>
{#if decks.length}<h2 class="mt">Decks named “{q}”</h2><DeckRows {ix} rows={decks} />{/if}

<style>
  ul { list-style: none; padding: 0; margin: 10px 0 0; }
  li { display: flex; justify-content: space-between; gap: 10px; padding: 6px 0; border-bottom: 1px solid var(--line); }
  li a { text-decoration: none; }
  .mt { margin: 28px 0 8px; }
</style>
