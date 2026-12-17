<script>
  // The Almanac: what thirty years of published lists say across events. Quiet charts (small multiples, a dot
  // strip), each with one sentence of reading and its numbers a click away. Built by scripts/build_trivia.py.
  import { loadAlmanac } from '../lib/data.js';
  import { href } from '../lib/router.svelte.js';
  import { isDay2 } from '../lib/scope.svelte.js';
  let { ix } = $props();
  let al = $state.raw(null);
  loadAlmanac().then((a) => (al = a));

  const METRICS = [
    ['lands', 'Lands', (v) => v.toFixed(1)],
    ['creatures', 'Creatures', (v) => v.toFixed(1)],
    ['mv', 'Average mana value of the spells', (v) => v.toFixed(2)],
    ['singles', 'One-of cards', (v) => v.toFixed(1)],
  ];
  // a year needs enough lists to say anything; thin years are left out rather than drawn as noise
  const rows = $derived(al ? al.trends[isDay2() ? 'all' : 'top8'].filter((r) => r.n >= 12) : []);
  const y0 = $derived(rows[0]?.y), y1 = $derived(rows.at(-1)?.y);
  // the trend: a 5-year rolling mean weighted by lists, drawn over the faint year-by-year line
  const smooth = $derived(rows.map((r) => {
    const win = rows.filter((x) => Math.abs(x.y - r.y) <= 2);
    const n = win.reduce((a, x) => a + x.n, 0);
    return Object.fromEntries([['y', r.y], ...METRICS.map(([k]) => [k, win.reduce((a, x) => a + x[k] * x.n, 0) / n])]);
  }));
  const S0 = $derived(smooth[2] ?? smooth[0]), S1 = $derived(smooth.at(-3) ?? smooth.at(-1));
  const W = 300, H = 74, PX = 4, PY = 10;
  const sx = (y) => PX + ((y - y0) / Math.max(1, y1 - y0)) * (W - 2 * PX);
  function scale(k) {
    const vs = rows.map((r) => r[k]);
    const lo = Math.min(...vs), hi = Math.max(...vs);
    return { lo, hi, sy: (v) => H - PY - ((v - lo) / Math.max(1e-9, hi - lo)) * (H - 2 * PY) };
  }
  let hover = $state(null);  // year under the pointer, shared by every small multiple
  function track(e) {
    const r = e.currentTarget.getBoundingClientRect();
    const x = ((e.clientX - r.left) / r.width) * W;
    hover = rows.reduce((b, row) => (Math.abs(sx(row.y) - x) < Math.abs(sx(b.y) - x) ? row : b), rows[0]).y;
  }

  // the winner's deck against its field: one dot per event, stacked by rank
  const winners = $derived(al?.winners ?? []);
  const maxRank = 12;
  const byRank = $derived(Array.from({ length: maxRank }, (_, i) =>
    winners.filter((w) => (i === maxRank - 1 ? w.rank >= maxRank : w.rank === i + 1)).sort((a, b) => a.y - b.y)));
  const firstOrSecond = $derived(winners.filter((w) => w.rank <= 2).length);
  const deep = $derived(winners.filter((w) => w.rank >= 5).length);
  let tip = $state(null);
  const pct = (x) => `${Math.round(x * 100)}%`;
</script>

<h1>Almanac</h1>
<p class="muted lede">Patterns</p>

{#if !al}<p class="muted">Loading…</p>
{:else}
  <section class="panel">
    <h2>How decks are built</h2>
    <p class="read">
      The average {isDay2() ? 'published' : 'Top 8'} Constructed list, {y0}–{y1}: each year faint, the five-year average in ink.
      Over that span lands went from about {S0.lands.toFixed(1)} to {S1.lands.toFixed(1)}, creatures from {S0.creatures.toFixed(1)} to {S1.creatures.toFixed(1)},
      and one-of cards from {S0.singles.toFixed(1)} to {S1.singles.toFixed(1)} a deck.
    </p>
    <div class="multiples" role="group" aria-label="Deck composition by year" onpointerleave={() => (hover = null)}>
      {#each METRICS as [k, label, fmt] (k)}
        {@const s = scale(k)}
        {@const lo = rows.find((r) => r[k] === s.lo)}
        {@const hi = rows.find((r) => r[k] === s.hi)}
        {@const h = rows.find((r) => r.y === hover)}
        <figure>
          <figcaption>{label}</figcaption>
          <svg viewBox="0 0 {W} {H}" role="img" aria-label="{label}: {fmt(rows[0][k])} in {y0}, {fmt(rows.at(-1)[k])} in {y1}; low {fmt(s.lo)} in {lo.y}, high {fmt(s.hi)} in {hi.y}"
            onpointermove={track}>
            <path class="raw" d={rows.map((r, i) => `${i ? 'L' : 'M'}${sx(r.y).toFixed(1)},${s.sy(r[k]).toFixed(1)}`).join('')} />
            <path d={smooth.map((r, i) => `${i ? 'L' : 'M'}${sx(r.y).toFixed(1)},${s.sy(r[k]).toFixed(1)}`).join('')} />
            <circle class="ext" cx={sx(lo.y)} cy={s.sy(lo[k])} r="2.5"><title>Low: {fmt(s.lo)} in {lo.y}</title></circle>
            <circle class="ext" cx={sx(hi.y)} cy={s.sy(hi[k])} r="2.5"><title>High: {fmt(s.hi)} in {hi.y}</title></circle>
            <circle class="end" cx={sx(y1)} cy={s.sy(smooth.at(-1)[k])} r="3.5" />
            {#if h}<line class="cross" x1={sx(h.y)} x2={sx(h.y)} y1="0" y2={H} /><circle class="hov" cx={sx(h.y)} cy={s.sy(h[k])} r="4" />{/if}
          </svg>
          <p class="axis">
            {#if h}<span><b>{fmt(h[k])}</b> in {h.y} <span class="muted">· {h.n} lists · 5-yr avg {fmt(smooth.find((x) => x.y === h.y)[k])}</span></span>
            {:else}<span>{y0}</span><span class="muted">range {fmt(s.lo)}–{fmt(s.hi)}</span><span>{y1} <b>{fmt(smooth.at(-1)[k])}</b></span>{/if}
          </p>
        </figure>
      {/each}
    </div>
    <details>
      <summary>The numbers</summary>
      <div class="scroll"><table class="small num">
        <thead><tr><th>Year</th><th>Lists</th>{#each METRICS as [, l] (l)}<th>{l}</th>{/each}</tr></thead>
        <tbody>{#each rows as r (r.y)}<tr><td>{r.y}</td><td>{r.n}</td>{#each METRICS as [k, , fmt] (k)}<td>{fmt(r[k])}</td>{/each}</tr>{/each}</tbody>
      </table></div>
      <p class="small muted">Complete 60- and 61-card Constructed main decks that pass the archive's checks. Years with fewer than 12 lists are left out.</p>
    </details>
  </section>

  <section class="panel">
    <h2>Did the most-played deck win?</h2>
    <p class="read">
      At {winners.length} events with a big enough published Day 2 field, the winner's deck was the field's
      most- or second-most-played in {firstOrSecond}. In {deep}, it was the 5th most-played or rarer.
    </p>
    <div class="strip" role="img" aria-label="Winners by how popular their deck was in the field">
      {#each byRank as col, i (i)}
        <div class="rank">
          <div class="dots">
            {#each col as w (w.e)}
              <a class="dot" class:cards={w.method === 'cards'} href={href('event/' + w.e)} aria-label="{w.name}: {w.arch}, the {w.rank === 1 ? 'most-played' : `#${w.rank}`} deck, {pct(w.share)} of the field"
                onpointerenter={() => (tip = w)} onpointerleave={() => (tip = null)} onfocus={() => (tip = w)} onblur={() => (tip = null)}></a>
            {/each}
          </div>
          <span class="k">{i === maxRank - 1 ? `${maxRank}+` : i + 1}</span>
        </div>
      {/each}
    </div>
    <p class="axis"><span class="muted">← the field's most-played deck</span><span class="muted">rarer decks →</span></p>
    <p class="tip small" aria-live="polite">{#if tip}<b>{tip.name}</b>: {tip.arch}, {tip.rank === 1 ? 'the most-played deck' : `#${tip.rank} in the field`} ({pct(tip.share)} of {tip.n} lists){:else}<span class="muted">Each dot is an event; hollow ones were counted by shared cards. Point at one for its winner.</span>{/if}</p>
    <details>
      <summary>Every event</summary>
      <div class="scroll"><table class="small">
        <thead><tr><th>Event</th><th>Winning deck</th><th class="num">Rank in field</th><th class="num">Share</th><th>Decks told apart by</th></tr></thead>
        <tbody>{#each winners as w (w.e)}<tr><td><a href={href('event/' + w.e)}>{w.name}</a></td><td>{w.arch}</td><td class="num">{w.rank}{w.ties > 1 ? ' (tied)' : ''}</td><td class="num">{pct(w.share)}</td><td class="muted">{w.method === 'cards' ? 'shared cards' : 'coverage names'}</td></tr>{/each}</tbody>
      </table></div>
      <p class="small muted">Rank among the published Day 2 lists in the winner's format. Where coverage named the decks consistently ({winners.filter((w) => w.method !== 'cards').length} events, solid dots), each Top 8 deck takes the name of the Day 2 decks it's closest to. Elsewhere ({winners.filter((w) => w.method === 'cards').length} events, hollow dots), lists that share most of their cards count as one deck, named after their most common coverage name or their signature card. Events with fewer than 30 published lists in the winner's format are left out.</p>
    </details>
  </section>

  <section class="panel">
    <h2>Cards that outran their field</h2>
    <p class="read">Cards far more common in a Top 8 than in that event's Day 2 field. Most of the time it's the deck, not the card; the ones listed here were a build choice, or turned up in several different decks.</p>
    <p class="over-head small muted"><span>Card and event</span><span title="Its share of Top 8 lists divided by its share of the Day 2 field">Top 8 share ÷ field share</span></p>
    <ul class="over">
      {#each al.over.slice(0, 5) as o (o.e + o.oid)}
        <li><a href={href('card/' + o.oid)}>{o.card}</a> <span class="muted">at <a href={href('event/' + o.e)}>{o.name}</a>: {o.k} of {o.t8} Top 8 lists, {pct(o.f / o.n)} of the field</span> <b class="lift">{o.lift}×</b></li>
      {/each}
    </ul>
    {#if al.over.length > 5}
      <details><summary>{al.over.length - 5} more</summary>
        <ul class="over">{#each al.over.slice(5) as o (o.e + o.oid)}
          <li><a href={href('card/' + o.oid)}>{o.card}</a> <span class="muted">at <a href={href('event/' + o.e)}>{o.name}</a>: {o.k} of {o.t8} Top 8 lists, {pct(o.f / o.n)} of the field</span> <b class="lift">{o.lift}×</b></li>
        {/each}</ul>
      </details>
    {/if}
  </section>

  <section class="panel">
    <h2>Records</h2>
    <div class="records">
      {#each al.records as r (r.title)}
        <div>
          <h3>{r.title}</h3>
          <ol>
            {#each r.items.slice(0, 3) as it, i (i)}
              <li><b class="v">{it.v}</b><span><a href={href(it.href)}>{it.who}</a> <span class="muted small e">{it.e}</span></span></li>
            {/each}
          </ol>
        </div>
      {/each}
    </div>
  </section>
  <p class="small muted">From {al.validated.toLocaleString()} Constructed lists that pass the archive's checks; {al.flagged} with impossible card counts or unreadable cards are left out (<a href={href('audit')}>see the audit</a>).</p>
{/if}

<style>
  .lede { max-width: 62ch; margin-bottom: 20px; }
  section { margin-bottom: 16px; }
  .read { max-width: 68ch; margin: 6px 0 16px; }
  .multiples { display: grid; grid-template-columns: repeat(4, minmax(0, 1fr)); gap: 20px 28px; }
  @media (max-width: 900px) { .multiples { grid-template-columns: repeat(2, minmax(0, 1fr)); } }
  figure { margin: 0; }
  figcaption { font-size: 13px; color: var(--muted); margin-bottom: 4px; }
  svg { width: 100%; height: auto; display: block; overflow: visible; touch-action: none; }
  path { fill: none; stroke: var(--ink); stroke-width: 2; stroke-linejoin: round; vector-effect: non-scaling-stroke; }
  path.raw { stroke: var(--line); stroke-width: 1.25; }
  .ext { fill: var(--muted); }
  .end { fill: var(--accent); }
  .hov { fill: var(--raise); stroke: var(--ink); stroke-width: 2; }
  .cross { stroke: var(--line); stroke-width: 1; vector-effect: non-scaling-stroke; }
  .axis { display: flex; justify-content: space-between; gap: 8px; font-size: 12px; margin: 4px 0 0; font-variant-numeric: tabular-nums; }
  details { margin-top: 14px; }
  summary { cursor: pointer; color: var(--accent); font-size: 13px; min-height: 28px; }
  .num { font-variant-numeric: tabular-nums; }
  .strip { display: grid; grid-template-columns: repeat(12, 1fr); gap: 6px; align-items: end; min-height: 150px; border-bottom: 1px solid var(--line); padding-bottom: 2px; }
  .rank { display: flex; flex-direction: column; align-items: center; justify-content: flex-end; height: 100%; position: relative; }
  .dots { display: flex; flex-direction: column-reverse; gap: 2px; align-items: center; }
  .dot { width: 9px; height: 9px; border-radius: 50%; background: var(--ink); box-shadow: 0 0 0 2px var(--panel); display: block; }
  .dot.cards { background: var(--panel); box-shadow: inset 0 0 0 1.5px var(--ink), 0 0 0 2px var(--panel); }
  .dot:hover, .dot:focus-visible { background: var(--accent); outline: none; transform: scale(1.4); }
  .rank .k { position: absolute; bottom: -22px; font-size: 12px; color: var(--muted); }
  .strip + .axis { margin-top: 26px; }
  .tip { min-height: 22px; margin: 6px 0 0; }
  .over { list-style: none; padding: 0; margin: 0; display: grid; gap: 8px; }
  .over li { display: flex; gap: 8px; align-items: baseline; flex-wrap: wrap; }
  .lift { margin-left: auto; font-variant-numeric: tabular-nums; }
  .records { display: grid; grid-template-columns: repeat(auto-fit, minmax(300px, 1fr)); gap: 24px 36px; }
  .records ol { grid-template-columns: max-content 1fr; column-gap: 12px; row-gap: 6px; }
  .records li { display: contents; }
  .records .e { white-space: nowrap; }
  .over-head { display: flex; justify-content: space-between; border-bottom: 1px solid var(--line); padding-bottom: 4px; margin: 0 0 8px; }
  h3 { font-size: 13px; color: var(--muted); font-weight: 500; margin: 0 0 6px; }
  ol { margin: 0; padding-left: 0; list-style: none; display: grid; gap: 4px; }
  .v { font-variant-numeric: tabular-nums; }
</style>
