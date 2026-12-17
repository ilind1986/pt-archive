<script>
  // A table of deck-index rows (from ix.decks), newest first, each opening the deck drawer.
  import { href, go } from '../lib/router.svelte.js';
  import { ordinal, TYPES, deckPath } from '../lib/data.js';
  let { ix, rows, extra = null } = $props();
</script>
<div class="scroll">
  <table>
    <thead><tr><th>Year</th><th>Event</th><th>Place</th><th>Player</th><th>Deck</th>{#if extra}<th>{extra.label}</th>{/if}</tr></thead>
    <tbody>
      {#each rows as r (r.e + (r.d2 ? 'd' : '') + r.i)}
        <tr class="link" onclick={() => go(deckPath(r))}>
          <td>{r.y}</td>
          <td><a href={href(`event/${r.e}`)} onclick={(e) => e.stopPropagation()}>{ix.eventById[r.e]?.name}</a></td>
          <td>{r.pl ? ordinal(r.pl) : '—'}{#if r.d2}<span class="small muted"> · Day 2</span>{/if}</td>
          <td>{r.p}</td>
          <td><a href={href(deckPath(r))}><i class="dot fam-{r.f}"></i> {r.a ?? (r.lim ? 'Limited deck' : 'Decklist')}</a>
            <span class="small muted">{TYPES[r.t] ?? ''}</span></td>
          {#if extra}<td>{extra.cell(r)}</td>{/if}
        </tr>
      {/each}
    </tbody>
  </table>
</div>
<style> a { text-decoration: none; } td a { display: inline-flex; align-items: center; gap: 6px; } </style>
