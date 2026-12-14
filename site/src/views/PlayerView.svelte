<script>
  import { href } from '../lib/router.svelte.js';
  import { ordinal } from '../lib/data.js';
  import DeckRows from '../components/DeckRows.svelte';
  let { ix, id } = $props();
  const p = $derived(ix.playerById[id]);
  const rows = $derived(ix.decks.filter((d) => d.pid === id).sort((a, b) => a.y - b.y));
  const finishes = $derived((p?.top8s ?? []).map((t) => ({ ...t, ev: ix.eventById[t.event_id] })).sort((a, b) => a.ev.date.localeCompare(b.ev.date)));
</script>

{#if !p}<p>No player with this id in the archive.</p>
{:else}
  <h1>{p.name}</h1>
  {#if p.aliases.length}<p class="muted">Also listed as {p.aliases.join(', ')}</p>{/if}
  <p class="big">{p.top8s.length} Top 8 {p.top8s.length === 1 ? 'finish' : 'finishes'} in the archive{#if p.top8s.filter((t) => t.place === 1).length}, <b>{p.top8s.filter((t) => t.place === 1).length} {p.top8s.filter((t) => t.place === 1).length === 1 ? 'win' : 'wins'}</b>{/if}.</p>
  <div class="finishes">
    {#each finishes as f (f.event_id)}
      <a class="chip" class:on={f.place === 1} href={href('event/' + f.event_id)}>{ordinal(f.place)} · {f.ev.name}</a>
    {/each}
  </div>
  <h2 class="mt">Decks</h2>
  {#if rows.length}<DeckRows {ix} {rows} />{:else}<p class="muted">No decklists recovered yet.</p>{/if}
{/if}

<style>
  .big { font-size: 20px; }
  .finishes { display: flex; flex-wrap: wrap; gap: 6px; }
  .finishes a { text-decoration: none; }
  .mt { margin: 32px 0 8px; }
</style>
