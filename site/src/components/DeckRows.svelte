<script>
  // A table of deck-index rows (from ix.decks), newest first, each opening the deck drawer.
  import { href, go } from '../lib/router.svelte.js';
  import { ordinal, TYPES, deckPath } from '../lib/data.js';
  import { Sort } from '../lib/sort.svelte.js';
  import SortTh from './SortTh.svelte';
  let { ix, rows, extra = null } = $props();
  const s = new Sort();
  const by = $derived({
    y: (r) => ix.eventById[r.e]?.date ?? String(r.y), e: (r) => ix.eventById[r.e]?.name, pl: (r) => r.pl ?? null,
    p: (r) => r.p, a: (r) => r.a ?? (r.lim ? 'Limited deck' : 'Decklist'), x: (r) => extra?.cell(r),
  });
  const shown = $derived(s.apply(rows, by));
</script>
<div class="scroll">
  <table>
    <thead><tr><SortTh {s} k="y" label="Year" /><SortTh {s} k="e" label="Event" /><SortTh {s} k="pl" label="Place" /><SortTh {s} k="p" label="Player" /><SortTh {s} k="a" label="Deck" />{#if extra}<SortTh {s} k="x" label={extra.label} />{/if}</tr></thead>
    <tbody>
      {#each shown as r (r.e + (r.d2 ? 'd' : '') + r.i)}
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
