<script>
  import { href, go } from '../lib/router.svelte.js';
  import Notes from './Notes.svelte';
  import { ordinal, small, TYPES } from '../lib/data.js';
  import CardName from './CardName.svelte';
  import Mana from './Mana.svelte';
  import { cost, colorName } from '../lib/colors.js';
  let { ix, ev, d } = $props();

  const ORDER = ['Creature', 'Planeswalker', 'Instant', 'Sorcery', 'Artifact', 'Enchantment', 'Land', 'Unknown'];
  const LABEL = { Creature: 'Creatures', Planeswalker: 'Planeswalkers', Instant: 'Instants', Sorcery: 'Sorceries',
    Artifact: 'Artifacts', Enchantment: 'Enchantments', Land: 'Lands', Unknown: 'Unidentified' };
  function kind(oid) {
    const t = oid ? ix.cards[oid]?.t.split(' // ')[0] ?? '' : '';
    if (!t) return 'Unknown';
    if (t.includes('Creature')) return 'Creature';
    if (t.includes('Land')) return 'Land';
    return ORDER.find((k) => t.includes(k)) ?? 'Unknown';
  }
  // card images: spells in the source's order, lands at the end (as in the List view)
  const isLand = (oid) => /\bLand\b/.test((ix.cards[oid]?.t ?? '').split(' // ')[0]);
  const landsLast = (list) => [...list.filter(([, oid]) => !isLand(oid)), ...list.filter(([, oid]) => isLand(oid))];
  const groups = $derived(
    ORDER.map((k) => [k, d.main.filter(([, oid]) => kind(oid) === k)])
      .filter(([, cs]) => cs.length)
      .map(([k, cs]) => [k, cs.sort((a, b) => (ix.cards[a[1]]?.c ?? 0) - (ix.cards[b[1]]?.c ?? 0)), cs.reduce((n, c) => n + c[0], 0)])
  );
  const nMain = $derived(d.main.reduce((n, c) => n + c[0], 0));
  const nSide = $derived(d.side.reduce((n, c) => n + c[0], 0));
  const curveMax = $derived(Math.max(1, ...Object.values(d.curve ?? {})));
  let mode = $state('visual');

  const close = () => go('event/' + ev.id);
  function onkey(e) { if (e.key === 'Escape') close(); }
  let panel;
  $effect(() => { panel?.focus(); });
  // every deck on this deck's Top 8 row (a player's other formats, a team's other seats), playoff decks first
  const day2 = $derived(d.stage === 'day2');
  const row = $derived(day2 ? [d] : ev.decks.filter((x) => x.placing === d.placing)
    .toSorted((a, b) => (a.stage === 'swiss') - (b.stage === 'swiss')));
  const teamRow = $derived(new Set(row.map((x) => x.player)).size > 1);
  function tabLabel(x) {
    const same = row.filter((y) => y.format === x.format);
    if (same.length === 1) return x.format;
    if (teamRow) return `${x.format} · ${x.player.split(' ')[0]}`;
    return `${x.format} · ${x.stage === 'swiss' ? 'Swiss' : `Top ${ev.cut || 8}`}`;
  }
  // why this deck is in its family: its name, or (when inferred) the named decks its card mix is closest to
  const famWhy = $derived(d.family_source === 'inferred'
    ? `Inferred from what the deck plays: its mix of creatures, answers, card draw and mana is closest to named ${d.family} decks such as ${(d.family_like ?? []).join(', ')} (${Math.round((d.family_conf ?? 0) * 100)}% of the vote).`
    : d.family_source === 'curated' ? 'Family set by hand.' : `Family from the deck's name.`);
</script>

<svelte:window onkeydown={onkey} />
<div class="scrim" onclick={close} role="presentation"></div>
<div class="drawer" role="dialog" aria-modal="true" aria-label="{d.player}'s deck" tabindex="-1" bind:this={panel}>
  <header>
    <div>
      <span class="small muted">{#if day2}{d.place ? ordinal(d.place) + ' · ' : ''}{ev.name} · Played on Day 2{d.points != null ? ` · ${d.points} points` : ''}{:else}{ordinal(d.placing)} · {ev.name} · {d.stage === 'swiss' ? 'Played in the Swiss rounds' : `Played in the Top ${ev.cut || 8}`}{/if}</span>
      <h2><Mana cost={cost(d.c || 'C')} size={22} /> {d.archetype ?? `${colorName(d.c)} ${d.limited ? 'draft deck' : 'deck'}`}</h2>
      <p class="fmtline">
        {#if row.length > 1}
          <span class="seg" role="tablist" aria-label="Decks on this row">
            {#each row as x (x.i)}
              <button role="tab" class:on={x === d} aria-selected={x === d} onclick={() => go(`event/${ev.id}/deck/${x.i}`)}>{tabLabel(x)}</button>
            {/each}
          </span>
        {:else}<span class="fmt">{d.format}</span>{/if}
        {#if d.family}<span class="fam" class:guess={d.family_source === 'inferred'} title={famWhy}><i class="dot fam-{d.family}"></i>{d.family}{#if d.family_source === 'inferred'}<span class="muted"> · inferred</span>{/if}</span>{:else}<span class="fam guess" title="Not enough named decks like this one to place it in a family."><i class="dot fam-unclassified"></i>unclassified</span>{/if}
      </p>
      {#if d.player_id}<a href={href('player/' + d.player_id)}>{d.player}</a>{:else}<span class="pname">{d.player}</span>{/if}
    </div>
    <button class="x" onclick={close} aria-label="Close">×</button>
  </header>

  <div class="meta">
    <span class="fid {d.fidelity}">{d.fidelity}</span>
    <span class="small">{nMain} main{nSide ? ` · ${nSide} sideboard` : ''}</span>
    <a class="small muted" href={d.source_url} rel="noopener">Source ↗</a>
  </div>
  {#if d.note}<p class="small muted">{d.note}</p>{/if}
  <Notes kind="decks" id="{ev.id}/{day2 ? 'day2' : 'deck'}/{d.i}" />

  {#if d.curve}
    <div class="stats">
      <div>
        <h3 class="small muted">Mana curve</h3>
        <div class="curve">
          {#each ['0', '1', '2', '3', '4', '5', '6', '7+'] as k (k)}
            <div class="col"><span class="b" style:height="{((d.curve?.[k] ?? 0) / curveMax) * 100}%"></span><span class="n" class:zero={!d.curve?.[k]}>{d.curve?.[k] ?? 0}</span><span class="k">{k}</span></div>
          {/each}
        </div>
      </div>
      <div>
        <h3 class="small muted">Mix</h3>
        <p class="mix">{d.creatures} creatures<br />{d.spells} other spells<br />{d.lands} lands</p>
      </div>
    </div>
  {/if}

  <div class="tabs">
    <button class="chip" class:on={mode === 'visual'} onclick={() => (mode = 'visual')}>Card images</button>
    <button class="chip" class:on={mode === 'list'} onclick={() => (mode = 'list')}>List</button>
  </div>

  {#if mode === 'list'}
    <div class="groups">
      {#each groups as [k, cs, n] (k)}
        <section>
          <h3>{LABEL[k]} <span class="muted">{n}</span></h3>
          <ul>
            {#each cs as [q, oid, name], i (i)}
              <li><span class="q">{q}</span><CardName {ix} {oid} {name} /><Mana cost={oid ? ix.cards[oid]?.m : ''} /></li>
            {/each}
          </ul>
        </section>
      {/each}
      {#if d.side.length}
        <section>
          <h3>Sideboard <span class="muted">{nSide}</span></h3>
          <ul>{#each d.side as [q, oid, name], i (i)}<li><span class="q">{q}</span><CardName {ix} {oid} {name} /><Mana cost={oid ? ix.cards[oid]?.m : ''} /></li>{/each}</ul>
        </section>
      {/if}
    </div>
  {:else}
    {#each [['Main deck', landsLast(d.main)], ['Sideboard', d.side]] as [label, list] (label)}
      {#if list.length}
        <h3 class="vis-h">{label}</h3>
        <div class="visual">
          {#each list as [q, oid, name], i (i)}
            <a class="stack" href={oid ? href('card/' + oid) : undefined} title="{q} × {name}" style:--n={Math.min(q, 4)}>
              {#each Array(Math.min(q, 4)) as _, j (j)}
                {#if oid && ix.cards[oid]?.img}<img src={small(ix.cards[oid].img)} alt={j ? '' : name} loading="lazy" style:--j={j} />
                {:else}<span class="ph" style:--j={j}>{name}</span>{/if}
              {/each}
              {#if q > 1}<span class="badge">{q}</span>{/if}
            </a>
          {/each}
        </div>
      {/if}
    {/each}
  {/if}
</div>

<style>
  .scrim { position: fixed; inset: 0; background: rgb(0 0 0 / .32); z-index: 20; animation: fade .2s; }
  .drawer {
    position: fixed; z-index: 21; top: 0; right: 0; bottom: 0; width: min(720px, 100vw); overflow-y: auto;
    background: var(--panel); box-shadow: var(--shadow); padding: 24px; animation: slide .25s cubic-bezier(.2, .8, .2, 1);
  }
  .drawer:focus { outline: none; }
  @keyframes slide { from { transform: translateX(40px); opacity: 0; } }
  @keyframes fade { from { opacity: 0; } }
  header { display: flex; justify-content: space-between; gap: 12px; }
  header h2 { font-size: 28px; margin: 4px 0; display: flex; align-items: center; gap: 10px; flex-wrap: wrap; }
  .fmtline { margin: 2px 0 6px; display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .fam { display: inline-flex; align-items: center; gap: 6px; font-size: 13px; padding: 2px 10px; border-radius: 99px; border: 1px solid var(--line); cursor: help; }
  .fam.guess { border-style: dashed; }
  .fam .dot { width: 8px; height: 8px; border-radius: 50%; display: inline-block; }
  .fmt { display: inline-block; font-size: 13px; font-weight: 600; padding: 2px 10px; border-radius: 99px; background: var(--bg); border: 1px solid var(--line); }
  header a, .pname { text-decoration: none; font-weight: 500; }
  .x { width: 44px; height: 44px; border-radius: 50%; border: 1px solid var(--line); background: var(--raise); font-size: 24px; line-height: 1; flex: none; }
  .meta { display: flex; gap: 12px; align-items: center; flex-wrap: wrap; margin: 14px 0; }
  .stats { display: grid; grid-template-columns: 1.4fr 1fr; gap: 20px; padding: 16px; background: var(--raise); border-radius: var(--radius); margin-bottom: 16px; }
  .curve { display: grid; grid-template-columns: repeat(8, 1fr); gap: 6px; height: 96px; margin-top: 8px; }
  .curve .col { display: grid; grid-template-rows: 1fr auto auto; align-items: end; justify-items: center; font-size: 12px; }
  .curve .b { width: 100%; background: var(--ink); border-radius: 3px 3px 0 0; min-height: 1px; }
  .curve .k { color: var(--muted); }
  .curve .n.zero { color: var(--muted); }
  .mix { margin: 8px 0 10px; font-size: 14px; }
  .tabs { display: flex; gap: 6px; margin-bottom: 12px; }
  .groups { columns: 2 260px; column-gap: 24px; }
  section { break-inside: avoid; margin-bottom: 16px; }
  ul { list-style: none; padding: 0; margin: 6px 0 0; }
  li { display: flex; gap: 8px; align-items: baseline; padding: 3px 0; border-bottom: 1px solid var(--line); }
  li :global(.mana) { margin-left: auto; }
  .q { width: 1.4em; text-align: right; color: var(--muted); flex: none; }
  .vis-h { margin: 16px 0 8px; }
  .visual { display: grid; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); gap: 12px 10px; }
  .stack { position: relative; display: block; aspect-ratio: 488 / 680; margin-bottom: calc((var(--n) - 1) * 14px); }
  .stack img, .ph { position: absolute; left: 0; width: 100%; border-radius: 6px; top: calc(var(--j) * 14px); box-shadow: 0 1px 3px rgb(0 0 0 / .3); }
  .ph { aspect-ratio: 488 / 680; background: var(--raise); border: 1px solid var(--line); font-size: 11px; padding: 6px; }
  .badge { position: absolute; right: 4px; bottom: calc((var(--n) - 1) * -14px + 4px); background: var(--ink); color: var(--bg); font-size: 12px; font-weight: 600; padding: 0 7px; border-radius: 99px; }
  @media (max-width: 600px) { .stats { grid-template-columns: 1fr; } .drawer { padding: 16px; } }
</style>
