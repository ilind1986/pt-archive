<script>
  import { Sort } from '../lib/sort.svelte.js';
  import SortTh from './SortTh.svelte';
  // The legal card pool of one event: one tile per card, lit when it reached a deck. The decks counted are the
  // Top 8's, or the published Day 2 field's: in the Day 2 view, and for a format the Top 8 didn't play.
  // Groups double as a breakdown: how much of each colour / type / set / mana value was played.
  import { loadPool } from '../lib/data.js';
  import { route, go, href } from '../lib/router.svelte.js';
  import { preview } from '../lib/preview.svelte.js';
  import CardName from './CardName.svelte';
  import { isDay2 } from '../lib/scope.svelte.js';
  let { ix, ev } = $props();

  let parts = $state.raw(null), err = $state(null);
  $effect(() => {
    parts = null; err = null;
    loadPool(ev.id).then((p) => (parts = p)).catch((e) => (err = e.message));
  });

  const pi = $derived(Math.min(+(route.query.get('part') || 0), (parts?.length ?? 1) - 1));
  const by = $derived(route.query.get('by') || 'color');
  const part = $derived(parts?.[pi]);
  const basis = $derived(!part ? null : part.day2 && (isDay2() || !part.n_decks) ? 'day2' : part.n_decks ? 'top8' : null);
  const nDecks = $derived(basis === 'day2' ? part.day2.n : basis === 'top8' ? part.n_decks : 0);
  const who = $derived(basis === 'day2' ? 'Day 2' : 'Top 8');
  const pool = $derived(!part ? [] : basis !== 'day2' ? part.cards : part.cards.map((c) => {
    const [main, side, copies] = c.d2 ?? [0, 0, 0];
    return { ...c, main, side, copies, played: main + side > 0 };
  }));
  // why a format shows no decks: the playoff was another format, or its decks were never published
  const why = $derived(!part || basis ? null
    : ev.playoff && ev.playoff !== part.label ? `The Top ${ev.cut || 8} played ${ev.playoff}, and no ${part.label} decks from this event were published, so this shows the legal pool only.`
    : part.type === 'limited' ? `${part.label} decks from this event weren't published, so this shows the legal pool only.`
    : 'No decklists from this format have been recovered yet, so this shows the legal pool only.');
  function setQ(k, v) {
    const p = new URLSearchParams(route.query);
    p.set(k, v);
    go(`event/${ev.id}/pool?${p}`);
  }

  const setName = $derived(Object.fromEntries(ev.formats.flatMap((f) => f.sets.map((s) => [s.code, s.name]))));
  const COLOR = { W: 'White', U: 'Blue', B: 'Black', R: 'Red', G: 'Green', M: 'Multicolor', C: 'Colorless', L: 'Land' };
  const TYPE_ORDER = ['Creature', 'Instant', 'Sorcery', 'Enchantment', 'Artifact', 'Land', 'Other'];
  const colorKey = (c) => (c.t.includes('Land') ? 'L' : c.col.length > 1 ? 'M' : c.col || 'C');
  const typeKey = (c) => {
    const t = c.t.split(' // ')[0];
    return t.includes('Land') ? 'Land' : t.includes('Creature') ? 'Creature' : TYPE_ORDER.find((k) => t.includes(k)) ?? 'Other';
  };
  const mvKey = (c) => (c.t.includes('Land') ? 'Land' : c.cmc >= 7 ? '7+' : String(c.cmc));
  const GROUPINGS = {
    color: { label: 'Colour', key: colorKey, order: Object.keys(COLOR), name: (k) => COLOR[k] },
    type: { label: 'Card type', key: typeKey, order: TYPE_ORDER, name: (k) => k },
    set: { label: 'First printed in', key: (c) => c.set, order: null, name: (k) => setName[k] ?? k.toUpperCase() },
    mv: { label: 'Mana value', key: mvKey, order: ['0', '1', '2', '3', '4', '5', '6', '7+', 'Land'], name: (k) => (k === 'Land' ? 'Lands' : `Mana value ${k}`) },
  };

  const totals = $derived.by(() => {
    if (!part) return null;
    const played = pool.filter((c) => c.played);
    return {
      legal: pool.length, played: played.length,
      main: played.filter((c) => c.main).length,
      copies: pool.reduce((n, c) => n + c.copies, 0),
    };
  });

  // Main-deck cards A–Z, then sideboard-only A–Z, then never played A–Z.
  const band = (c) => (c.main ? 0 : c.side ? 1 : 2);

  const groups = $derived.by(() => {
    if (!part) return [];
    const g = GROUPINGS[by] ?? GROUPINGS.color;
    const m = Object.groupBy(pool, g.key);
    const order = g.order ?? part.sets;
    return order.filter((k) => m[k]).map((k) => {
      const cs = m[k].toSorted((a, b) => band(a) - band(b) || a.n.localeCompare(b.n));
      const played = cs.filter((c) => c.played).length;
      return { k, name: g.name(k), cards: cs, played, copies: cs.reduce((n, c) => n + c.copies, 0) };
    });
  });

  const rs = new Sort();
  const rankedSorted = $derived(rs.apply(ranked, { n: (c) => c.n, main: (c) => c.main || null, copies: (c) => c.copies || null,
    side: (c) => c.side || null, set: (c) => setName[c.set] ?? c.set }));
  const ranked = $derived(part ? pool.filter((c) => c.played).toSorted((a, b) => b.main - a.main || b.copies - a.copies || b.side - a.side) : []);
  let showAll = $state(false);

  // Find a card: matching tiles are ringed, the rest dim.
  let find = $state('');
  const needle = $derived(find.trim().toLowerCase());
  const hit = (c) => needle.length > 1 && c.n.toLowerCase().includes(needle);
  const hits = $derived(part && needle.length > 1 ? pool.filter(hit) : []);

  // Hover previews (pointer devices); tap/click pins a card in the detail panel (all devices).
  let pinned = $state.raw(null);
  const pct = (a, b) => (b ? Math.round((a / b) * 1000) / 10 : 0);
  const usage = (c) => !nDecks ? 'Legal at this event'
    : c.main ? `In ${c.main} of ${nDecks} ${who} main decks (${pct(c.main, nDecks)}%) · ${c.copies} ${c.copies === 1 ? 'copy' : 'copies'}${c.side ? ` · +${c.side} sideboard` : ''}`
    : c.side ? `Sideboard only, in ${c.side} of ${nDecks} ${who} decks` : `Legal, but not in any ${who} deck`;
  const cardAt = (el) => {
    const t = el.closest?.('[data-g]');
    return t ? groups[+t.dataset.g]?.cards[+t.dataset.i] : null;
  };
  function over(e) {
    const c = cardAt(e.target);
    if (!c || !c.img || matchMedia('(hover: none)').matches) return (preview.img = null);
    const r = e.target.getBoundingClientRect();
    preview.img = c.img;
    preview.caption = `${c.n} · ${usage(c)}`;
    preview.x = r.right + 270 < innerWidth ? r.right + 12 : Math.max(8, r.left - 256);
    preview.y = Math.min(Math.max(8, r.top - 140), innerHeight - 420);
  }
  const out = () => { preview.img = null; preview.caption = null; };
  function pick(e) {
    const c = cardAt(e.target);
    if (c) pinned = c;
  }
  $effect(() => () => out());

  const tileColor = (c) => {
    const k = colorKey(c);
    return k === 'M' ? '#c9a54a' : k === 'L' ? '#9b8560' : k === 'W' ? '#c8b46a' : `var(--${k})`;
  };
  const strength = (c) => (nDecks ? 0.4 + 0.6 * Math.min(1, (c.main || c.side * 0.5) / nDecks) : 1);
</script>

{#if err}<p>Couldn't load this pool ({err}).</p>
{:else if !part}<p class="muted">Loading the card pool…</p>
{:else}
  {#if parts.length > 1}
    <div class="parts seg" role="tablist" aria-label="Format">
      {#each parts as p, k (p.label)}
        <button class:on={k === pi} role="tab" aria-selected={k === pi} onclick={() => setQ('part', k)}>{p.label}</button>
      {/each}
    </div>
  {/if}

  <dl class="figures" style:--n={basis ? 4 : 2}>
    <div><dt>{totals.legal.toLocaleString()}</dt><dd>cards legal<span class="small muted">basic lands not counted</span></dd></div>
    {#if basis}
      <div><dt>{totals.played}</dt><dd>{basis === 'day2' ? 'played on Day 2' : 'reached a Top 8 deck'}<span class="small muted">{pct(totals.played, totals.legal)}% of the pool</span></dd></div>
      <div><dt>{totals.main}</dt><dd>in a main deck<span class="small muted">{pct(totals.main, totals.legal)}% of the pool</span></dd></div>
      <div><dt>{nDecks}</dt><dd>{who} decklists<span class="small muted">{basis === 'day2' ? 'published, in this format' : 'in this format'}</span></dd></div>
    {:else}
      <div><dt>{part.sets.length}</dt><dd>{part.sets.length === 1 ? 'set' : 'sets'}<span class="small muted">{part.sets.map((c) => setName[c] ?? c.toUpperCase()).join(', ')}</span></dd></div>
    {/if}
  </dl>
  {#if why}<p class="note">{why}</p>{/if}
  {#if part.outside.length}
    <p class="note small">Played but outside the computed pool: {part.outside.join(', ')}. See the source notes for why.</p>
  {/if}

  <div class="controls">
    <div class="by" role="group" aria-label="Group cards by">
      <span class="small muted">Group by</span>
      {#each Object.entries(GROUPINGS) as [k, g] (k)}
        <button class="chip" class:on={by === k} onclick={() => setQ('by', k)}>{g.label}</button>
      {/each}
    </div>
    <label class="find">
      <span class="small muted">Find in pool</span>
      <input type="search" bind:value={find} placeholder="Card name" />
      {#if needle.length > 1}<span class="small muted">{hits.length} legal{#if hits.length}, {hits.filter((c) => c.played).length} played{/if}</span>{/if}
    </label>
  </div>
  {#if hits.length}
    <div class="hits">
      {#each hits.toSorted((a, b) => b.played - a.played || b.main - a.main).slice(0, 12) as c (c.key)}
        <button class="chip" class:on={pinned === c} onclick={() => (pinned = c)}>
          <i class="tile" class:on={c.main} class:side={!c.main && c.side} style:--c={tileColor(c)}></i>{c.n}
        </button>
      {/each}
      {#if hits.length > 12}<span class="small muted">+{hits.length - 12} more</span>{/if}
    </div>
  {/if}

  {#if basis}<div class="legend small muted">
    <span><i class="tile" style:background="var(--ink)"></i> in {who} main decks (stronger = more decks)</span>
    <span><i class="tile side" style:--c="var(--ink)"></i> sideboard only</span>
    <span><i class="tile"></i> legal, never played</span>
  </div>{/if}

  <div class="stage">
    <div class="field" class:finding={needle.length > 1} onmouseover={over} onmouseleave={out} onclick={pick} role="presentation">
      {#each groups as g, gi (g.k)}
        <section class="group">
          <header>
            <h3>{g.name}</h3>
            {#if basis}<span class="stat"><b>{g.played}</b> of {g.cards.length} played · {pct(g.played, g.cards.length)}%</span>{:else}<span class="stat">{g.cards.length} cards</span>{/if}
            {#if totals.copies}<span class="stat muted">{pct(g.copies, totals.copies)}% of {who} main-deck cards</span>{/if}
          </header>
          <div class="meter" aria-hidden="true" class:off={!basis}><span style:width="{pct(g.played, g.cards.length)}%"></span></div>
          <div class="tiles">
            {#each g.cards as c, i (c.key)}
              <i class="tile" class:on={c.main} class:side={!c.main && c.side} class:hit={hit(c)} class:pin={pinned === c}
                data-g={gi} data-i={i} style:--c={tileColor(c)} style:--s={strength(c)}></i>
            {/each}
          </div>
        </section>
      {/each}
    </div>

    <aside class="detail" class:open={pinned}>
      {#if pinned}
        <button class="x" onclick={() => (pinned = null)} aria-label="Close">×</button>
        {#if pinned.img}<img src={pinned.img} alt={pinned.n} />{/if}
        <div>
          <h3>{pinned.n}</h3>
          <p class="small muted">{pinned.t} · {setName[pinned.set] ?? pinned.set}</p>
          <p class="small">{usage(pinned)}</p>
          {#if ix.oidByName[pinned.n]}
            <a class="small" href={href('card/' + ix.oidByName[pinned.n])}>Every appearance →</a>
          {:else}
            <a class="small" href="https://scryfall.com/search?q=!%22{encodeURIComponent(pinned.n)}%22" rel="noopener" target="_blank">View on Scryfall ↗</a>
          {/if}
        </div>
      {:else}
        <p class="small muted hint">Hover a tile to preview a card. Click one to pin its details here.</p>
      {/if}
    </aside>
  </div>

  {#if ranked.length}
    <section class="panel ranked">
      <h2>Cards that made it</h2>
      <p class="small muted">{ranked.length} of {totals.legal.toLocaleString()} legal cards, by share of the {nDecks} {who} decks that played them in the main deck.</p>
      <div class="scroll">
        <table>
          <thead><tr><SortTh s={rs} k="n" label="Card" /><SortTh s={rs} k="main" label="{who} main decks" cls="w" /><SortTh s={rs} k="copies" label="Copies" /><SortTh s={rs} k="side" label="Sideboard" /><SortTh s={rs} k="set" label="Set" cls="hide-sm" /></tr></thead>
          <tbody>
            {#each showAll ? rankedSorted : rankedSorted.slice(0, 25) as c (c.key)}
              <tr>
                <td><CardName {ix} oid={ix.oidByName[c.n] ?? null} name={c.n} /></td>
                <td class="w"><span class="pbar"><span style:width="{pct(c.main, nDecks)}%"></span></span>{c.main ? `${pct(c.main, nDecks)}%` : '—'}</td>
                <td>{c.copies || '—'}</td>
                <td>{c.side || '—'}</td>
                <td class="hide-sm muted small">{setName[c.set] ?? c.set}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      {#if ranked.length > 25}
        <button class="more" onclick={() => (showAll = !showAll)}>{showAll ? 'Show fewer' : `Show all ${ranked.length}`}</button>
      {/if}
    </section>
  {/if}
{/if}

<style>
  .meter.off { display: none; }
  .parts { flex-wrap: wrap; margin-bottom: 16px; }
  .figures { display: grid; grid-template-columns: repeat(var(--n, 4), 1fr); gap: 1px; margin: 0 0 12px; background: var(--line); border-radius: var(--radius); overflow: hidden; }
  @media (max-width: 700px) { .figures { grid-template-columns: 1fr 1fr; } }
  .figures div { background: var(--panel); padding: 16px 18px; }
  dt { font-size: 34px; font-weight: 700; line-height: 1; }
  dd { margin: 6px 0 0; display: grid; }
  .note { background: var(--panel); border-left: 3px solid var(--accent); padding: 10px 14px; border-radius: 6px; }
  .controls { display: flex; flex-wrap: wrap; gap: 12px 24px; align-items: end; justify-content: space-between; margin: 20px 0 10px; }
  .by { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; }
  .by > span { margin-right: 4px; }
  .find { display: grid; gap: 4px; }
  .find input { height: 40px; border-radius: 8px; border: 1px solid var(--line); background: var(--raise); padding: 0 10px; font-size: 16px; width: min(260px, 100%); }
  .hits { display: flex; flex-wrap: wrap; gap: 6px; align-items: center; margin: -2px 0 14px; }
  .hits .tile { width: 8px; height: 11px; cursor: inherit; }
  .legend { display: flex; flex-wrap: wrap; gap: 6px 18px; margin-bottom: 12px; }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }

  .stage { display: grid; grid-template-columns: minmax(0, 1fr) 260px; gap: 20px; align-items: start; }
  .field { display: grid; gap: 22px; }
  .group header { display: flex; flex-wrap: wrap; align-items: baseline; gap: 4px 14px; }
  .group h3 { font-size: 15px; min-width: 9em; }
  .stat { font-size: 13px; }
  .meter { height: 3px; background: var(--line); border-radius: 2px; margin: 6px 0 8px; overflow: hidden; }
  .meter span { display: block; height: 100%; background: var(--accent); }
  .tiles { display: flex; flex-wrap: wrap; gap: 3px; }
  .tile {
    --s: 1; width: 11px; height: 15px; border-radius: 2px; display: inline-block; flex: none;
    background: color-mix(in srgb, var(--line) 70%, transparent); cursor: pointer;
  }
  .tile.on { background: var(--c); opacity: var(--s); box-shadow: inset 0 0 0 1px rgb(0 0 0 / .18); }
  .tile.side { background: transparent; box-shadow: inset 0 0 0 1.5px var(--c); }
  .tile:hover, .tile.pin { outline: 2px solid var(--accent); outline-offset: 1px; opacity: 1; }
  .finding .tile:not(.hit) { opacity: .18; }
  .finding .tile.hit { outline: 2px solid var(--accent); outline-offset: 1px; opacity: 1; }

  .detail { position: sticky; top: 100px; background: var(--panel); border-radius: var(--radius); padding: 14px; min-height: 120px; }
  .detail img { width: 100%; border-radius: 10px; display: block; margin-bottom: 10px; }
  .detail h3 { font-size: 17px; }
  .detail p { margin: 6px 0; }
  .detail a { text-decoration: none; color: var(--accent); font-weight: 500; }
  .x { position: absolute; top: 8px; right: 8px; width: 36px; height: 36px; border-radius: 50%; border: 1px solid var(--line); background: var(--raise); font-size: 20px; line-height: 1; z-index: 1; }
  .hint { margin: 0; }
  @media (max-width: 860px) {
    .stage { grid-template-columns: 1fr; }
    .detail { display: none; }
    .detail.open {
      display: grid; grid-template-columns: 96px 1fr; gap: 12px; position: fixed; left: 8px; right: 8px; bottom: 8px; top: auto;
      z-index: 30; box-shadow: var(--shadow); padding-right: 48px;
    }
    .detail.open img { margin: 0; }
    .tile { width: 9px; height: 13px; }
  }

  .ranked { margin-top: 32px; }
  .ranked p { margin: 4px 0 12px; }
  .w { min-width: 180px; }
  .pbar { display: inline-block; width: 110px; height: 8px; background: var(--line); border-radius: 99px; margin-right: 10px; vertical-align: middle; overflow: hidden; }
  .pbar span { display: block; height: 100%; background: var(--ink); }
  .more { margin-top: 12px; background: none; border: 0; color: var(--accent); padding: 0; min-height: 36px; font-weight: 500; }
  @media (max-width: 600px) { .hide-sm { display: none; } .w { min-width: 0; } .pbar { width: 56px; } }
</style>
