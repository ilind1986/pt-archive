<script>
  // Explore every archived Top 8 deck with filters; state lives in the URL so views can be shared.
  import { route, go } from '../lib/router.svelte.js';
  import { FAMILIES, TYPES } from '../lib/data.js';
  import DeckRows from '../components/DeckRows.svelte';
  import { scopedDecks, isDay2 } from '../lib/scope.svelte.js';
  let { ix } = $props();
  const q = $derived(route.query);
  const years = ix.years.filter((y) => ix.decks.some((d) => d.y === y));
  const from = $derived(+(q.get('from') || years[0]));
  const to = $derived(+(q.get('to') || years.at(-1)));
  const types = $derived((q.get('type') || '').split(',').filter(Boolean));
  const fams = $derived((q.get('family') || '').split(',').filter(Boolean));
  const card = $derived(q.get('card') || '');
  // Finals by default (a light first load); "Any" is stored as place=all so it survives a reload
  const place = $derived(q.has('place') ? (q.get('place') === 'all' ? '' : q.get('place')) : '2');
  const stage = $derived(q.get('stage') || '');

  function set(k, v, more = {}) {
    const p = new URLSearchParams(route.query);
    for (const [key, val] of Object.entries({ [k]: v, ...more })) val === '' || val == null ? p.delete(key) : p.set(key, val);
    go('decks' + (p.toString() ? '?' + p : ''));
  }
  const toggle = (k, list, v) => set(k, (list.includes(v) ? list.filter((x) => x !== v) : [...list, v]).join(','));

  let cardText = $state(q.get('card') ? ix.cards[q.get('card')]?.n ?? '' : '');
  const matches = $derived(cardText.length > 1 && !ix.oidByName[cardText]
    ? Object.entries(ix.cards).filter(([, c]) => c.n.toLowerCase().includes(cardText.toLowerCase())).slice(0, 8) : []);

  const all = $derived(scopedDecks(ix));
  const rows = $derived(all.filter((d) =>
    d.y >= from && d.y <= to &&
    (!types.length || types.includes(d.t)) &&
    (!fams.length || fams.includes(d.f ?? 'none')) &&
    (!card || d.c.includes(card) || d.s.includes(card)) &&
    (!place || (!d.d2 && (place === 'win' ? d.pl === 1 : d.pl <= +place))) &&
    (!stage || (stage === 'swiss' ? d.sw : stage === 'day2' ? d.d2 : !d.sw && !d.d2))
  ).sort((a, b) => a.y - b.y || a.e.localeCompare(b.e) || !!a.d2 - !!b.d2 || (a.pl ?? 9999) - (b.pl ?? 9999)));
</script>

<h1>Decks</h1>
<p class="muted">{rows.length.toLocaleString()} of {all.length.toLocaleString()} decks {isDay2() ? 'played by Day 2 players, where the lists were published' : 'played by Top 8 finishers'}</p>

<div class="layout">
  <aside class="panel filters">
    <fieldset><legend>Finish</legend>
      {#each [['', 'Any'], ...(isDay2() ? [['8', 'Top 8']] : []), ['4', 'Top 4'], ['2', 'Finals'], ['win', 'Winners']] as [v, l] (v)}
        <button class="chip" class:on={place === v} onclick={() => set('place', v === '' ? 'all' : v === '2' ? '' : v)}>{l}</button>
      {/each}
    </fieldset>
    <label>Years
      <span class="range">
        <select value={from} onchange={(e) => set('from', e.target.value)}>{#each years as y (y)}<option>{y}</option>{/each}</select>
        to
        <select value={to} onchange={(e) => set('to', e.target.value)}>{#each years as y (y)}<option>{y}</option>{/each}</select>
      </span>
    </label>
    <fieldset><legend>Format</legend>
      {#each Object.entries(TYPES).filter(([k]) => all.some((d) => d.t === k)) as [k, l] (k)}
        <button class="chip" class:on={types.includes(k)} onclick={() => toggle('type', types, k)}>{l}</button>
      {/each}
    </fieldset>
    <fieldset><legend>Strategy</legend>
      {#each FAMILIES as f (f)}
        <button class="chip" class:on={fams.includes(f)} onclick={() => toggle('family', fams, f)}><i class="dot fam-{f}"></i>{f}</button>
      {/each}
    </fieldset>
    <fieldset><legend>Played in</legend>
      {#each [['', 'Any round'], ['top8', 'Top 8'], ['swiss', 'Swiss'], ...(isDay2() ? [['day2', 'Day 2 only']] : [])] as [v, l] (v)}
        <button class="chip" class:on={stage === v} onclick={() => set('stage', v, v === 'day2' && place ? { place: 'all' } : {})} title={v === 'swiss' ? 'Other formats Top 8 players played during the Swiss rounds of mixed-format events' : v === 'day2' ? 'Decks of Day 2 players who missed the Top 8' : undefined}>{l}</button>
      {/each}
    </fieldset>
    <label>Contains card
      <input type="search" bind:value={cardText} placeholder="e.g. Necropotence"
        oninput={() => { if (!cardText) set('card', ''); else if (ix.oidByName[cardText]) set('card', ix.oidByName[cardText]); }} />
    </label>
    {#if matches.length}
      <ul class="sugg">{#each matches as [oid, c] (oid)}<li><button onclick={() => { cardText = c.n; set('card', oid); }}>{c.n}</button></li>{/each}</ul>
    {/if}
    {#if [...q.keys()].some((k) => k !== 'place') || place !== '2'}<button class="reset" onclick={() => { cardText = ''; go('decks'); }}>Reset filters</button>{/if}
  </aside>
  <div>{#if rows.length}<DeckRows {ix} {rows} />{:else}<p class="muted">No decks match these filters.</p>{/if}</div>
</div>

<style>
  .layout { display: grid; grid-template-columns: 280px minmax(0, 1fr); gap: 20px; align-items: start; margin-top: 16px; }
  @media (max-width: 860px) { .layout { grid-template-columns: 1fr; } }
  .filters { display: grid; gap: 18px; position: sticky; top: 90px; }
  fieldset { border: 0; padding: 0; margin: 0; display: flex; flex-wrap: wrap; gap: 6px; }
  legend, label { font-size: 13px; color: var(--muted); margin-bottom: 6px; }
  label { display: grid; gap: 6px; }
  .range { display: flex; gap: 8px; align-items: center; color: var(--ink); }
  select, input { height: 40px; border-radius: 8px; border: 1px solid var(--line); background: var(--raise); padding: 0 10px; font-size: 16px; color: var(--ink); }
  select { padding-right: 34px; appearance: none; cursor: pointer;
    background: var(--raise) url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='12' height='8' viewBox='0 0 12 8'%3E%3Cpath d='M1 1.5l5 5 5-5' fill='none' stroke='%23888' stroke-width='1.6' stroke-linecap='round' stroke-linejoin='round'/%3E%3C/svg%3E") no-repeat right 12px center; }
  .sugg { list-style: none; padding: 0; margin: -10px 0 0; border: 1px solid var(--line); border-radius: 8px; background: var(--raise); }
  .sugg button { width: 100%; text-align: left; background: none; border: 0; padding: 8px 10px; min-height: 40px; }
  .sugg button:hover { background: var(--panel); }
  .reset { background: none; border: 0; color: var(--accent); text-align: left; padding: 0; min-height: 32px; }
</style>
