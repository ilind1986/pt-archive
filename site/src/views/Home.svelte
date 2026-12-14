<script>
  import { href } from '../lib/router.svelte.js';
  import { fmtDate } from '../lib/data.js';
  let { ix } = $props();
  const covered = ix.events.filter((e) => e.covered);
  const eras = Object.entries(Object.groupBy(ix.events, (e) => e.year)).sort((a, b) => a[0] - b[0]);
  const topPlayers = [...ix.players].sort((a, b) => b.top8s.length - a.top8s.length).slice(0, 8);
  const topCards = Object.entries(ix.cardDecks)
    .map(([oid, ds]) => ({ oid, n: ds.filter((x) => !x.side && !x.d.lim).length }))
    .filter((c) => !ix.cards[c.oid].t.startsWith('Basic'))
    .sort((a, b) => b.n - a.n).slice(0, 8);
  const figures = [
    [covered.length, 'events archived', `of ${ix.events.length} since 1996`],
    [ix.decks.length, 'Top 8 decklists', 'every one linked to its source'],
    [ix.players.length, 'Top 8 players', ''],
    [Object.keys(ix.cards).length, 'different cards played', ''],
  ];
</script>

<section class="hero">
  <div>
    <h1>Every Pro Tour Top 8, and the cards that were legal on the day.</h1>
    <p class="lede">
      Pick a year on the dial above. Open any event to see its formats, banned list, bracket and the exact
      deck each player brought. Archive coverage currently runs from the first Pro Tour in February 1996 through 1999.
    </p>
    <p><a class="cta" href={href('event/1998-pt-rome')}>Start with Combo Winter: PT Rome 1998</a></p>
  </div>
  <dl class="figures">
    {#each figures as [n, label, sub] (label)}
      <div><dt>{n.toLocaleString()}</dt><dd>{label}{#if sub}<span class="muted small">{sub}</span>{/if}</dd></div>
    {/each}
  </dl>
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
    <h2>Most-played cards in constructed Top 8s</h2>
    <ol class="rank">
      {#each topCards as c (c.oid)}
        <li><a href={href('card/' + c.oid)}>{ix.cards[c.oid].n}</a><span>{c.n} decks</span></li>
      {/each}
    </ol>
  </div>
</section>

<section class="eras">
  <h2>All events</h2>
  {#each eras as [y, evs] (y)}
    <div class="era">
      <a class="y" href={href('year/' + y)}>{y}</a>
      <div class="evs">
        {#each evs as e (e.id)}
          <a href={href(e.covered ? 'event/' + e.id : 'year/' + y)} class="chip" class:muted={!e.covered} title={fmtDate(e.date)}>{e.name}</a>
        {/each}
      </div>
    </div>
  {/each}
</section>

<style>
  .hero { display: grid; grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr); gap: 40px; align-items: end; margin-bottom: 40px; }
  @media (max-width: 860px) { .hero { grid-template-columns: 1fr; } }
  .lede { font-size: 18px; max-width: 60ch; color: var(--muted); }
  .cta { display: inline-block; background: var(--accent); color: var(--accent-ink); text-decoration: none; padding: 10px 18px; border-radius: 99px; font-weight: 600; }
  .figures { display: grid; grid-template-columns: 1fr 1fr; gap: 1px; margin: 0; background: var(--line); border-radius: var(--radius); overflow: hidden; }
  .figures div { background: var(--panel); padding: 18px; }
  dt { font-size: 40px; font-weight: 700; line-height: 1; }
  dd { margin: 6px 0 0; display: grid; }
  .rank { margin: 12px 0 0; padding: 0; list-style: none; counter-reset: r; }
  .rank li { display: flex; justify-content: space-between; gap: 12px; padding: 7px 0; border-bottom: 1px solid var(--line); counter-increment: r; }
  .rank li::before { content: counter(r); color: var(--muted); width: 1.6em; }
  .rank li a { flex: 1; text-decoration: none; }
  .rank li span { color: var(--muted); }
  .eras { margin-top: 40px; }
  .era { display: grid; grid-template-columns: 64px 1fr; gap: 12px; padding: 10px 0; border-bottom: 1px solid var(--line); }
  .y { font-weight: 600; text-decoration: none; }
  .evs { display: flex; flex-wrap: wrap; gap: 6px; }
  .evs a { text-decoration: none; }
</style>
