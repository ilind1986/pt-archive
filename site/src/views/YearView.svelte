<script>
  import FormatLabel from '../components/FormatLabel.svelte';
  import { href } from '../lib/router.svelte.js';
  import { fmtDate } from '../lib/data.js';
  import FamilyBar from '../components/FamilyBar.svelte';
  let { ix, year } = $props();
  const evs = $derived(ix.events.filter((e) => e.year === year).sort((a, b) => a.date.localeCompare(b.date)));
</script>

<h1>{year}</h1>
<p class="muted">{evs.length} {evs.length === 1 ? 'event' : 'events'}</p>

<div class="cards">
  {#each evs as e (e.id)}
    <a class="ev panel" href={e.covered ? href('event/' + e.id) : e.source_url} class:off={!e.covered}>
      <span class="small muted">{fmtDate(e.date)} · {e.location}</span>
      <h2>{e.name}</h2>
      <span><FormatLabel label={e.format_label} cut={e.cut} /></span>
      <span class="small">Won by <b>{e.winner}</b>{e.players ? ` · ${e.players} players` : ''}</span>
      {#if e.covered}
        <span class="small muted">{e.with_deck} of {e.n_top8} Top {e.cut || 8} decklists</span>
        <FamilyBar families={e.families ?? []} legend={false} />
      {:else}
        <span class="small muted">Decklists not yet archived. Opens the MTG Wiki page.</span>
      {/if}
    </a>
  {/each}
</div>

<style>
  h1 { margin-bottom: 4px; }
  .cards { display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 280px), 1fr)); gap: 16px; margin-top: 24px; }
  .ev { display: grid; gap: 6px; text-decoration: none; align-content: start; transition: transform .15s, box-shadow .15s; }
  .ev:hover { transform: translateY(-2px); box-shadow: var(--shadow); }
  .ev.off { background: transparent; border: 1px dashed var(--line); }
</style>
