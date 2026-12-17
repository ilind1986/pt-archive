<script>
  import { href, go } from '../lib/router.svelte.js';
  import { fmtDate, deckPath } from '../lib/data.js';
  import { scopedDecks, scopedCardDecks, isDay2 } from '../lib/scope.svelte.js';
  import CardName from '../components/CardName.svelte';
  let { ix } = $props();
  const covered = ix.events.filter((e) => e.n_decks > 0);
  // events already played: a scheduled event (no Top 8 yet) isn't counted as missing data
  const today = new Date().toISOString().slice(0, 10);
  const played = ix.events.filter((e) => e.date <= today);
  const eras = Object.entries(Object.groupBy(ix.events, (e) => e.year)).sort((a, b) => a[0] - b[0]);
  const topPlayers = [...ix.players].sort((a, b) => b.top8s.length - a.top8s.length).slice(0, 8);
  function randomDeck() {
    const all = scopedDecks(ix);
    go(deckPath(all[Math.floor(Math.random() * all.length)]));
  }
  const SPIKE_WEAVER = '7776b2dd-5795-458d-81da-54fed22d5ee2';
  const weaver = ix.cards[SPIKE_WEAVER];
  let mode = $state('constructed');
  let noLands = $state(false);
  // a land by its front face: modal double-faced spells with a land back (Sea Gate Restoration) stay in
  const isLand = (oid) => /\bLand\b/.test((ix.cards[oid].t ?? '').split('//')[0]);
  const topCards = $derived(Object.entries(scopedCardDecks(ix))
    .map(([oid, ds]) => ({ oid, n: ds.filter((x) => !x.side && x.d.lim === (mode === 'limited')).length }))
    .filter((c) => c.n && !ix.cards[c.oid].t.startsWith('Basic') && !(noLands && isLand(c.oid)))
    .sort((a, b) => b.n - a.n).slice(0, 8));
  // one person however their name is spelled across events: the player page id when there is one, else the name
  // folded to plain lowercase letters ("Gaëtan Bossy" = "Gaetan Bossy"; team rows "A; B; C" count each member)
  const fold = (n) => n.normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase().replace(/[^a-z]+/g, ' ').trim();
  function day2Players(rows) {
    const seen = new Set();
    for (const r of rows) {
      if (r.pid) seen.add('#' + r.pid);
      else for (const n of String(r.p || '').split(/;|\s&\s/)) if (fold(n)) seen.add(fold(n));
    }
    return seen.size;
  }
  const figures = $derived([
    [covered.length, 'events with decklists', `of ${played.length} played since 1996`],
    [scopedDecks(ix).length, 'decklists', isDay2() ? 'played by Day 2 players, each linked to its source' : 'played by Top 8 finishers, each linked to its source'],
    isDay2()
      ? [day2Players(scopedDecks(ix)), 'Day 2 players', 'with at least one published list']
      : [ix.players.length, 'Top 8 players', ''],
    [new Set(scopedDecks(ix).flatMap((d) => [...d.c, ...d.s])).size, 'different cards played', ''],
  ]);
</script>

<section class="hero">
  <div>
    <h1>Exploring the history of the Magic: The Gathering Pro Tour.</h1>
    <p class="actions">
      <button class="cta" onclick={randomDeck}>Jump to a random deck</button>
      <a class="quiet" href={href('about')}>Why this exists →</a>
    </p>
    <dl class="figures">
      {#each figures as [n, label, sub] (label)}
        <div><dt>{n.toLocaleString()}</dt><dd>{label}{#if sub}<span class="muted small">{sub}</span>{/if}</dd></div>
      {/each}
    </dl>
  </div>
  {#if weaver?.img}
    <a class="art" href={href('card/' + SPIKE_WEAVER)} title="Spike Weaver: the only 4-mana 0/0 to take down Worlds">
      <img src={weaver.img} alt="Spike Weaver, a Magic card from Exodus (1998)" width="488" height="680" fetchpriority="high" />
    </a>
  {/if}
</section>

<section class="grid2">
  <div class="panel">
    <h2>Most Top 8 appearances</h2>
    <ol class="rank">
      {#each topPlayers as p (p.id)}
        <li><a href={href('player/' + p.id)}>{p.name}</a><span>{p.top8s.length}</span></li>
      {/each}
    </ol>
  </div>
  <div class="panel">
    <div class="ph">
      <h2>Most-played cards by {isDay2() ? 'Day 2' : 'Top 8'} players</h2>
      <div class="seg" role="tablist" aria-label="Deck type">
        {#each [['constructed', 'Constructed'], ['limited', 'Limited']] as [k, l] (k)}
          <button role="tab" aria-selected={mode === k} class:on={mode === k} onclick={() => (mode = k)}>{l}</button>
        {/each}
      </div>
    </div>
    <ol class="rank">
      {#each topCards as c (c.oid)}
        <li><span class="nm"><CardName {ix} oid={c.oid} name={ix.cards[c.oid].n} /></span><span>{c.n} decks</span></li>
      {/each}
    </ol>
    <div class="foot"><button class="tiny" aria-pressed={noLands} onclick={() => (noLands = !noLands)}
      title={noLands ? 'Show lands again' : 'Leave out lands'}>Non-lands{#if noLands} ✓{/if}</button></div>
  </div>
</section>

<section class="eras">
  <h2>All events</h2>
  {#each eras as [y, evs] (y)}
    <div class="era">
      <a class="y" href={href('year/' + y)}>{y}</a>
      <div class="evs">
        {#each evs as e (e.id)}
          <a href={href(e.covered ? 'event/' + e.id : 'year/' + y)} class="chip" class:muted={!e.covered} title="{e.name}, {fmtDate(e.date)}">{e.name.replace(/^\d{4} /, "")}</a>
        {/each}
      </div>
    </div>
  {/each}
</section>

<style>
  .hero {
    display: grid; grid-template-columns: minmax(0, 1fr) minmax(200px, 290px);
    gap: 48px; align-items: center; margin: 8px 0 44px;
  }
  .hero h1 { margin: 0 0 24px; max-width: 18ch; }
  .hero .figures { margin-top: 32px; grid-template-columns: repeat(4, minmax(0, 1fr)); }
  .art { display: block; transition: transform .2s; }
  .art:hover { transform: rotate(-1.5deg) translateY(-3px); }
  .art img { width: 100%; height: auto; display: block; border-radius: 4.75% / 3.5%; box-shadow: 0 18px 40px rgb(0 0 0 / .22), 0 2px 6px rgb(0 0 0 / .15); }
  @media (max-width: 900px) { .hero .figures { grid-template-columns: 1fr 1fr; } }
  @media (max-width: 640px) {
    /* phones: the card leads, as the page's centrepiece */
    .hero { grid-template-columns: 1fr; gap: 28px; margin-top: 4px; }
    .art { order: -1; width: min(72vw, 300px); margin: 4px auto 0; transform: rotate(-2deg); }
    .art:hover { transform: rotate(-3deg) translateY(-3px); }
  }
  .lede { font-size: 18px; max-width: 60ch; color: var(--muted); }
  .actions { display: flex; align-items: center; gap: 20px; flex-wrap: wrap; }
  .quiet { color: var(--muted); text-decoration: none; }
  .quiet:hover { color: var(--ink); }
  .cta { border: 0; cursor: pointer; font: inherit; display: inline-block; background: var(--accent); color: var(--accent-ink); text-decoration: none; padding: 10px 18px; border-radius: 99px; font-weight: 600; }
  .figures { display: grid; grid-template-columns: 1fr 1fr; gap: 1px; margin: 0; background: var(--line); border-radius: var(--radius); overflow: hidden; }
  .figures div { background: var(--panel); padding: 18px; }
  dt { font-size: 40px; font-weight: 700; line-height: 1; }
  dd { margin: 6px 0 0; display: grid; }
  .rank { margin: 12px 0 0; padding: 0; list-style: none; counter-reset: r; }
  .rank li { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-bottom: 1px solid var(--line); counter-increment: r; }
  .rank li::before { content: counter(r); color: var(--muted); width: 1.6em; }
  .rank li a, .rank .nm { flex: 1; text-decoration: none; }
  .ph { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; }
  .rank li span { color: var(--muted); }
  .foot { display: flex; justify-content: flex-end; margin-top: 8px; }
  .tiny { all: unset; cursor: pointer; font-size: 13px; color: var(--muted); padding: 2px 4px; border-radius: 4px; }
  .tiny:hover { color: var(--ink); }
  .tiny[aria-pressed='true'] { color: var(--accent); font-weight: 600; }
  .tiny:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; }
  .eras { margin-top: 40px; }
  .era { display: grid; grid-template-columns: 64px 1fr; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--line); }
  .y { font-weight: 600; text-decoration: none; }
  .evs { display: flex; flex-wrap: wrap; gap: 6px; }
  .evs a { text-decoration: none; transition: background .15s, color .15s, border-color .15s, transform .15s, box-shadow .15s; }
  .evs a:hover { background: var(--ink); color: var(--bg); border-color: var(--ink); transform: translateY(-1px); box-shadow: 0 3px 10px rgb(0 0 0 / .12); }
  .evs a.muted:hover { background: var(--raise); color: var(--ink); border-color: var(--accent); }
</style>
