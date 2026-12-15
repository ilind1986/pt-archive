<script>
  // Single-elimination Top 8 drawn on one grid: each later match sits centred across the rows of the
  // matches that fed it, found by who advanced (source tables don't always list matches in bracket order).
  import { href } from '../lib/router.svelte.js';
  import Mana from './Mana.svelte';
  import { cost, colorName } from '../lib/colors.js';
  let { matches = [], deckOf } = $props();
  const ROUNDS = ['QF', 'SF', 'F'];
  const names = { QF: 'Quarterfinals', SF: 'Semifinals', F: 'Final' };

  const layout = $derived.by(() => {
    const present = ROUNDS.filter((r) => matches.some((m) => m.round === r));
    const placed = []; // {m, col, row, span}
    let prev = null;
    present.forEach((r, col) => {
      const ms = matches.filter((m) => m.round === r);
      if (!prev) {
        ms.forEach((m, i) => placed.push({ m, col, row: i, span: 1 }));
      } else {
        const fed = ms.map((m) => {
          const src = prev.filter((p) => p.m.winner && (p.m.winner === m.a || p.m.winner === m.b));
          return src.length ? { row: Math.min(...src.map((p) => p.row)), end: Math.max(...src.map((p) => p.row + p.span)) } : null;
        });
        // fall back to even spacing when the feeding matches can't be identified
        const rows = Math.max(1, ...prev.map((p) => p.row + p.span));
        const step = rows / ms.length;
        ms.forEach((m, i) => {
          const f = fed[i];
          placed.push(f ? { m, col, row: f.row, span: f.end - f.row } : { m, col, row: Math.round(i * step), span: Math.max(1, Math.round(step)) });
        });
      }
      prev = placed.filter((p) => p.col === col);
    });
    const rows = Math.max(1, ...placed.map((p) => p.row + p.span));
    return { present, placed, rows };
  });
</script>

<div class="scroll">
  <div class="bracket" style:--cols={layout.present.length} style:--rows={layout.rows}>
    {#each layout.present as r, col (r)}
      <h3 class="muted small" style:grid-column={col + 1}>{names[r]}</h3>
    {/each}
    {#each layout.placed as p, i (i)}
      {@const m = p.m}
      <div class="match" class:final={m.round === 'F'} style:grid-column={p.col + 1} style:grid-row="{p.row + 2} / span {p.span}">
        {#each [[m.a, m.a_id, m.score_a], [m.b, m.b_id, m.score_b]] as [name, id, score] (id + name)}
          {@const d = deckOf(id)}
          <svelte:element this={d ? 'a' : 'div'} class="side" class:win={m.winner === name} class:link={!!d}
            href={d ? href(`event/${d.e}/deck/${d.i}`) : undefined} title={d ? `Open ${name}'s deck` : undefined}>
            <span class="who">
              <span class="name">{name}</span>
              {#if d?.lim}<span class="small muted arch"><Mana cost={cost(d.k || 'C')} size={14} /> {colorName(d.k)}</span>
              {:else if d?.a}<span class="small muted arch">{d.a}</span>{/if}
            </span>
            <span class="score">{score ?? ''}</span>
          </svelte:element>
        {/each}
      </div>
    {/each}
  </div>
</div>

<style>
  .scroll { overflow-x: auto; padding: 2px; margin: -2px; }
  .bracket {
    display: grid; grid-template-columns: repeat(var(--cols), minmax(200px, 1fr));
    grid-template-rows: auto repeat(var(--rows), minmax(0, 1fr)); gap: 12px 20px; min-width: calc(var(--cols) * 220px);
  }
  h3 { grid-row: 1; margin: 0; }
  .match {
    align-self: center; background: var(--raise); border-radius: 8px; overflow: hidden;
    border: 1px solid var(--line); position: relative;
  }
  .match.final { border-color: var(--ink); }
  .side { display: flex; justify-content: space-between; gap: 8px; padding: 6px 10px; }
  .side + .side { border-top: 1px solid var(--line); }
  .side.win { font-weight: 600; }
  .side.win .score { color: var(--accent); }
  .who { display: grid; }
  a.side { color: inherit; text-decoration: none; transition: background .15s; }
  a.side:hover { background: var(--panel); }
  a.side:hover .name { text-decoration: underline; text-underline-offset: 3px; }
  a.side:focus-visible { outline: 2px solid var(--accent); outline-offset: -2px; }
  .arch { font-weight: 400; display: inline-flex; align-items: center; gap: 6px; }
</style>
