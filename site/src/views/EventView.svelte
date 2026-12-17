<script>
  import { Sort } from '../lib/sort.svelte.js';
  import SortTh from '../components/SortTh.svelte';
  import FormatLabel from '../components/FormatLabel.svelte';
  import { loadEvent, loadEventDay2, fmtDate, ordinal, TYPES } from '../lib/data.js';
  import { scope, isDay2, ensureDay2 } from '../lib/scope.svelte.js';
  import { href, go } from '../lib/router.svelte.js';
  import FamilyBar from '../components/FamilyBar.svelte';
  import Bracket from '../components/Bracket.svelte';
  import CardName from '../components/CardName.svelte';
  import DeckDrawer from '../components/DeckDrawer.svelte';
  import PoolView from '../components/PoolView.svelte';
  import Notes from '../components/Notes.svelte';
  import Mana from '../components/Mana.svelte';
  import { cost, colorName } from '../lib/colors.js';
  let { ix, id, deck = null, day2Deck = null, tab: page = 'top8' } = $props();

  let ev = $state.raw(null), err = $state(null);
  $effect(() => {
    ev = null; err = null;
    loadEvent(id).then((d) => (ev = d)).catch((e) => (err = e.message));
  });
  // Day 2 decks beyond the Top 8: fetched when the Day 2 view is on, or when one of them is opened by link
  const hasDay2 = $derived(!!ix.eventById[id]?.day2);
  const wantDay2 = $derived(hasDay2 && (scope.day2 || day2Deck !== null));
  let d2 = $state.raw(null);
  $effect(() => {
    const k = id;
    d2 = null;
    if (wantDay2) loadEventDay2(k).then((x) => { if (k === id) d2 = x; });
  });
  $effect(() => { if (day2Deck !== null) ensureDay2(); });
  const day2On = $derived(isDay2() && !!d2);
  let d2Sort = $state('place');
  // which face of the Bracket / Day 2 panel shows: Day 2 while the Day 2 view is on, unless the reader flips it
  let faceChoice = $state(null);
  const face = $derived(!day2On ? 'bracket' : !ev?.bracket.length ? 'day2' : faceChoice ?? 'day2');
  // the panel turns over like a card when flipped
  const turn = (node) => (matchMedia('(prefers-reduced-motion: reduce)').matches ? { duration: 0 } : {
    duration: 280, css: (t) => `transform: perspective(900px) rotateY(${(1 - t) * -80}deg); opacity: ${Math.min(1, t * 1.6)}`,
  });
  const d2s = new Sort();
  const d2Rows = $derived(d2 ? [...d2.decks].sort(d2Sort === 'deck'
    ? (a, b) => deckName(a).localeCompare(deckName(b)) || (a.place ?? 9999) - (b.place ?? 9999) || a.player.localeCompare(b.player)
    : (a, b) => (a.place ?? 9999) - (b.place ?? 9999) || (b.points ?? -1) - (a.points ?? -1) || a.player.localeCompare(b.player)) : []);

  // playoff decks first, then what the player ran in the Swiss rounds
  const decksByPlace = $derived(ev ? Object.groupBy([...ev.decks].sort((a, b) => (a.stage === 'swiss') - (b.stage === 'swiss')), (d) => d.placing) : {});
  // the Top 8 table names formats only when the event's decks span more than one
  const multiFmt = $derived(ev ? new Set(ev.decks.map((d) => d.format)).size > 1 : false);
  const d0name = (d) => (d.limited ? null : d.archetype);  // a lone constructed deck keeps its archetype beside the symbols
  const deckName = (d) => d.archetype ?? `${colorName(d.c)} ${d.limited ? 'draft deck' : 'deck'}`;
  // formats that count for every row: those with at least one Top 8 deck here (no 1990s draft lists survive, so
  // Limited only counts where someone's draft deck was published)
  const fmts = $derived(ev ? [...new Set(ev.decks.filter((d) => d.placing <= (ev.cut || 8)).map((d) => d.format))] : []);
  const missing = (ds) => fmts.filter((f) => !ds.some((d) => d.format === f));
  // one status per row: the shared status when every list agrees and no format is missing, otherwise "partial"
  const rowFidelity = (ds) => (missing(ds).length || !ds.every((d) => d.fidelity === ds[0].fidelity) ? 'partial' : ds[0].fidelity);
  const fidTitle = (ds) => (ds.length > 1 || missing(ds).length
    ? [...ds.map((d) => `${multiFmt ? d.format : d.player}${multiFmt && new Set(ds.map((x) => x.player)).size > 1 ? ` (${d.player})` : ''}: ${d.fidelity}`),
       ...missing(ds).map((f) => `${f}: not found`)].join('\n')
    : undefined);
  const stageLabel = (d) => `${d.stage === 'swiss' ? 'Swiss' : 'Top ' + (ev.cut || 8)} · ${d.type === 'limited' ? 'Draft' : TYPES[d.type] ?? d.format}`;
  // the playoff placings, then any lower finishers whose decks were published (e.g. 5th-8th teams at Charleston 2006)
  const shown = $derived(ev ? ev.standings.filter((s) => s.place <= (ev.cut || 8) || decksByPlace[s.place]) : []);
  const mixed = $derived(ev ? ev.decks.some((d) => d.stage === 'swiss') : false);
  // the bracket shows the deck each player ran in the playoff, never one from the Swiss rounds
  const deckOf = (pid) => ix.decks.find((d) => d.e === id && d.pid === pid && !d.sw);
  let tab = $state('all');

  // Most-played cards per format: one picker entry per format the archived decks cover (Constructed vs Limited
  // when there's a single Constructed format), counted from the event's decks so Swiss decks are included.
  let fmt = $state(null);
  // the format spec's type, else the deck's own format name ("Legacy", "Modern decks") for events without specs
  const fmtOf = (d) => d.limited || d.type === 'limited' ? 'limited'
    : d.type || Object.keys(TYPES).find((k) => (d.format || '').toLowerCase().startsWith(k)) || 'other';
  const formats = $derived.by(() => {
    if (!ev) return [];
    // the playoff format first (it's the default), then the Swiss formats in the order they appear
    const playoff = (k) => ev.decks.some((d) => fmtOf(d) === k && d.stage !== 'swiss');
    const order = Object.keys(TYPES);  // standard, extended, modern, pioneer, legacy, vintage, block, limited
    const keys = [...new Set(statDecks.map(fmtOf))].sort((a, b) => playoff(b) - playoff(a) || order.indexOf(a) - order.indexOf(b));
    const constructed = keys.filter((k) => k !== 'limited');
    return keys.map((k) => [k, k === 'limited' ? 'Limited' : constructed.length === 1 ? 'Constructed' : TYPES[k] ?? k]);
  });
  const activeFmt = $derived(formats.some(([k]) => k === fmt) ? fmt : formats[0]?.[0]);
  const BASIC = /^Basic/;
  // the decks the stats count: the Top 8's, plus everyone else's from Day 2 when that view is on
  const statDecks = $derived(ev ? (day2On ? ev.decks.concat(d2.decks) : ev.decks) : []);
  const topCards = $derived.by(() => {
    if (!ev || !activeFmt) return null;
    const ds = statDecks.filter((d) => fmtOf(d) === activeFmt);
    const rows = new Map();
    for (const d of ds) for (const [q, oid, name] of d.main) {
      if (!oid) continue;
      const r = rows.get(oid) ?? rows.set(oid, { oid, name, copies: 0, decks: new Set() }).get(oid);
      r.copies += q; r.decks.add(d);
    }
    const list = [...rows.values()].map((r) => ({ ...r, share: r.decks.size / ds.length, t: ix.cards[r.oid]?.t ?? '' }))
      .sort((a, b) => b.decks.size - a.decks.size || b.copies - a.copies || a.name.localeCompare(b.name));
    const front = (r) => r.t.split(' // ')[0];
    return {
      n: ds.length,
      all: list.filter((r) => !BASIC.test(r.t)),
      creatures: list.filter((r) => front(r).includes('Creature')),
      spells: list.filter((r) => !front(r).includes('Creature') && !front(r).includes('Land')),
      lands: list.filter((r) => front(r).includes('Land') && !BASIC.test(r.t)),
    };
  });
</script>

{#if err}<p>Couldn't load this event ({err}).</p>
{:else if !ev}<p class="muted">Loading…</p>
{:else}
  <header class="head">
    <span class="muted">{fmtDate(ev.date)} · {ev.location}{ev.players ? ` · ${ev.players} players` : ''}</span>
    <h1>{ev.name}</h1>
    <p class="fmt"><FormatLabel label={ev.format_label} cut={ev.cut} />{#if ev.winner} · won by <b>{ev.winner}</b>{/if}</p>
    <a class="small muted" href={ev.source_url} rel="noopener">Event page on MTG Wiki ↗</a>
  </header>

  <nav class="pages" aria-label="Event sections">
    <a href={href('event/' + id)} class:on={page !== 'pool'} aria-current={page !== 'pool' ? 'page' : undefined}>Top {ev.cut || 8}</a>
    {#if ix.eventById[id]?.has_pool}
      <a href={href(`event/${id}/pool`)} class:on={page === 'pool'} aria-current={page === 'pool' ? 'page' : undefined}>Card pool</a>
    {/if}
  </nav>

  {#if page === 'pool'}
    <PoolView {ix} {ev} />
  {:else}
  <section class="layout">
    <div class="col">
      <div class="panel">
        <h2>Top {ev.cut || 8}</h2>
        {#if ev.families?.length}<div class="fam"><FamilyBar families={ev.families} /></div>{/if}
        {#if scope.day2 && !ev.upcoming && !hasDay2}
          <p class="note small muted">Only the Top {ev.cut || 8}'s decklists are archived for this event, so the Day 2 view shows the same decks.</p>
        {/if}
        {#if ev.upcoming}
          <p class="note small">{ev.name.replace(/^\d{4} /, '')} hasn't been played yet. It starts on {fmtDate(ev.date)}, and its Top {ev.cut || 8} will be added once the decklists are published. The Card pool tab shows what's legal as things stand.</p>
        {:else if ev.playoff_unpublished}
          <p class="note small">The Top {ev.cut || 8} was played in {ev.playoff}, and those decks were never published. Shown here: the decks these players ran in the Swiss rounds.</p>
        {:else if mixed}
          <p class="note small muted">Each player's Top {ev.cut || 8} deck comes first, then the {ev.decks.some((d) => d.stage === 'swiss' && d.type === 'limited') ? 'decks' : 'Constructed decks'} they played in the Swiss rounds.</p>
        {/if}
        {#if !ev.upcoming}
        <div class="scroll">
          <table>
            <thead><tr><th>Place</th><th>Player</th><th>Deck</th><th class="hide-sm">List</th></tr></thead>
            <tbody>
              {#each shown as s, k (s.place + s.player)}
                {@const ds = decksByPlace[s.place] ?? []}
                {#if s.place > (ev.cut || 8) && (k === 0 || shown[k - 1].place <= (ev.cut || 8))}
                  <tr class="beyond"><td colspan="4" class="small muted">Finished {ordinal(s.place)}–{ordinal(shown.at(-1).place)}, outside the Top {ev.cut || 8}</td></tr>
                {/if}
                <tr class:link={ds.length > 0} onclick={() => ds.length && go(`event/${id}/deck/${ds[0].i}`)}>
                  <td>{ordinal(s.place)}</td>
                  <td>{#if s.members}<span class="team">{#each s.members as m, mi (m.name)}{mi ? ', ' : ''}{#if m.id}<a href={href('player/' + m.id)} onclick={(e) => e.stopPropagation()}>{m.name}</a>{:else}{m.name}{/if}{/each}</span>{#if s.team}<span class="small muted"> · {s.team}</span>{/if}
                    {:else}<a href={href('player/' + (ds[0]?.player_id ?? ''))} onclick={(e) => e.stopPropagation()}>{s.player}</a>{/if}</td>
                  <td class="decks">
                    {#each Object.entries(Object.groupBy(ds, (d) => d.format)) as [f, gs], gi (f)}
                      {#if gi}<span class="sep muted">/</span>{/if}
                      <span class="grp">
                        {#each gs as d (d.i)}
                          <a class="sym" href={href(`event/${id}/deck/${d.i}`)} onclick={(e) => e.stopPropagation()}
                            title="{deckName(d)} · {d.player} · {stageLabel(d)}" aria-label="{d.player}'s {deckName(d)}, {d.format}">
                            <Mana cost={cost(d.c || 'C')} size={16} />
                          </a>
                        {/each}
                        {#if ds.length === 1 && d0name(ds[0])}<a class="name" href={href(`event/${id}/deck/${ds[0].i}`)} onclick={(e) => e.stopPropagation()}>{d0name(ds[0])}</a>{/if}
                        {#if multiFmt}<span class="muted small fmt">{f}</span>{/if}
                      </span>
                    {:else}<span class="muted">{s.archetype && !s.archetype.startsWith('|') ? s.archetype : '—'}</span>{/each}
                  </td>
                  <td class="hide-sm">{#if ds.length}<span class="fid {rowFidelity(ds)}" title={fidTitle(ds)}>{rowFidelity(ds)}</span>{:else}<span class="small muted">not found</span>{/if}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
        <Notes kind="events" {id} />
        {/if}
      </div>

      {#if ev.bracket.length || day2On}
        {@const info = ix.eventById[id].day2}
        <!-- one panel, two faces: the Top 8 bracket and the Day 2 field (people look at one or the other) -->
        <section class="panel" aria-label={face === 'day2' ? 'Day 2' : 'Bracket'}>
          <div class="ph">
            {#if ev.bracket.length && day2On}
              <div class="seg faces" role="tablist" aria-label="Show">
                {#each [['bracket', 'Bracket'], ['day2', 'Day 2']] as [k, l] (k)}
                  <button role="tab" aria-selected={face === k} class:on={face === k} onclick={() => (faceChoice = k)}>{l}</button>
                {/each}
              </div>
            {:else}<h2>{face === 'day2' ? 'Day 2' : 'Bracket'}</h2>{/if}
            {#if face === 'day2'}
          <div class="seg" role="tablist" aria-label="Order">
            {#each [['place', 'By finish'], ['deck', 'By deck']] as [k, l] (k)}
              <button role="tab" aria-selected={d2Sort === k} class:on={d2Sort === k} onclick={() => (d2Sort = k)}>{l}</button>
            {/each}
          </div>
            {/if}
          </div>
          {#key face}
            <div class="face" in:turn>
              {#if face === 'bracket'}
                <div class="mt"><Bracket matches={ev.bracket} {deckOf} /></div>
              {:else}
        {#if d2.families?.length}<div class="fam"><FamilyBar families={d2.families} /></div>{/if}
        <p class="small muted">
          {#if info.players}{info.players} players made Day 2.
          {:else if d2.coverage.whole_field}The coverage published every player's list without marking who made Day 2, so the whole field is here.
          {:else if info.cut_known === false && d2.coverage.rule && !/^no /.test(d2.coverage.rule)}The coverage published lists for {d2.coverage.rule.replace(/^all /, 'all the ')}: the closest record of Day 2 that survives.
          {:else if info.cut_known === false}The round pairings weren't published, so every published list is included.
          {:else}No Day 2 cut: every player's list counts.{/if}
          {#if d2.coverage.partial}Some of the coverage pages are lost, so lists are missing.{/if}
          {d2.field} of their {d2.field === 1 ? 'list is' : 'lists are'} archived: the Top {ev.cut || 8} above and {d2.decks.length} more below{#if info.published && info.players && info.published > info.players}, out of {info.published} published for the whole field{/if}.
          <a href={d2.coverage.event_page} target="_blank" rel="noopener">Source: {d2.coverage.source} ↗</a>
        </p>
        <div class="scroll d2list" tabindex="0" aria-label="Day 2 decks">
          <table>
            <thead><tr><SortTh s={d2s} k="pl" label="Place" /><SortTh s={d2s} k="p" label="Player" /><SortTh s={d2s} k="a" label="Deck" /><SortTh s={d2s} k="pts" label="Points" cls="hide-sm" /></tr></thead>
            <tbody>
              {#each d2s.apply(d2Rows, { pl: (d) => d.place ?? null, p: (d) => d.player, a: (d) => deckName(d), pts: (d) => d.points ?? null }) as d (d.i)}
                <tr class="link" onclick={() => go(`event/${id}/day2/${d.i}`)}>
                  <td>{d.place ? ordinal(d.place) : '—'}</td>
                  <td>{#if d.player_id}<a href={href('player/' + d.player_id)} onclick={(e) => e.stopPropagation()}>{d.player}</a>{:else}{d.player}{/if}</td>
                  <td><a class="name" href={href(`event/${id}/day2/${d.i}`)} onclick={(e) => e.stopPropagation()}><i class="dot fam-{d.family}"></i> {deckName(d)}</a>
                    {#if multiFmt || new Set(d2.decks.map((x) => x.format)).size > 1}<span class="small muted">{d.format}</span>{/if}</td>
                  <td class="hide-sm">{d.points ?? ''}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
              {/if}
            </div>
          {/key}
        </section>
      {/if}
      {#if scope.day2 && hasDay2 && !d2 && !ev.upcoming}<p class="muted">Loading Day 2 decks…</p>{/if}
    </div>

    <aside class="col">
      {#each ev.formats as f (f.label)}
        <div class="panel">
          <h2>{f.label}</h2>
          {#if f.note}<p class="small muted">{f.note}</p>{/if}
          {#if f.sets.length}
            <h3 class="mt">Legal sets</h3>
            <div class="chips">{#each f.sets as s (s.code)}{#if s.g}<a class="chip" href="https://gatherer.wizards.com/sets/{s.g}" target="_blank" rel="noopener" title="All {s.name} cards on Gatherer ↗">{s.name}</a>{:else}<span class="chip" title="{s.code.toUpperCase()} · not on Gatherer">{s.name}</span>{/if}{/each}</div>
            {#if f.pool_size}<p class="small muted">{f.pool_size.toLocaleString()} different cards legal</p>{/if}
          {:else}<p class="small muted">Card pool not yet curated.</p>{/if}
          {#if f.banned.length}
            <h3 class="mt">Banned</h3>
            <p class="list">{#each f.banned as n, i (n)}{i ? ', ' : ''}<CardName {ix} oid={ix.oidByName[n]} name={n} img={f.imgs?.[n]} />{/each}</p>
          {/if}
          {#if f.restricted.length}
            <h3 class="mt">Restricted (1 copy)</h3>
            <p class="list">{#each f.restricted as n, i (n)}{i ? ', ' : ''}<CardName {ix} oid={ix.oidByName[n]} name={n} img={f.imgs?.[n]} />{/each}</p>
          {/if}
        </div>
      {/each}

      {#if topCards}
        <div class="panel">
          <div class="ph">
            <h2>Most-played cards</h2>
            {#if formats.length > 1}
              <div class="seg" role="tablist" aria-label="Format">
                {#each formats as [k, l] (k)}
                  <button role="tab" aria-selected={activeFmt === k} class:on={activeFmt === k} onclick={() => (fmt = k)}>{l}</button>
                {/each}
              </div>
            {/if}
          </div>
          <div class="tabs">
            {#each [['all', 'All'], ['creatures', 'Creatures'], ['spells', 'Spells'], ['lands', 'Lands']] as [k, l] (k)}
              <button class="chip" class:on={tab === k} onclick={() => (tab = k)}>{l}</button>
            {/each}
          </div>
          <table class="small">
            <thead><tr><th>Card</th><th>Copies</th><th>Decks</th></tr></thead>
            <tbody>
              {#each topCards[tab].slice(0, 12) as c (c.oid)}
                <tr><td><CardName {ix} oid={c.oid} name={c.name} /></td><td>{c.copies}</td><td>{Math.round(c.share * 100)}%</td></tr>
              {/each}
            </tbody>
          </table>
          <p class="small muted">Main decks of the {topCards.n} {activeFmt === 'limited' ? 'draft' : formats.length > 1 && formats.find(([k]) => k === activeFmt)?.[1] !== 'Constructed' ? TYPES[activeFmt] ?? '' : 'Constructed'} {topCards.n === 1 ? 'list' : 'lists'} played by this event's {day2On ? 'Day 2 players' : `Top ${ev.cut || 8}`}.</p>
        </div>
      {/if}
    </aside>
  </section>

  {/if}

  {#if deck !== null && ev.decks[deck]}
    <DeckDrawer {ix} {ev} d={ev.decks[deck]} />
  {:else if day2Deck !== null && d2?.decks[day2Deck]}
    <DeckDrawer {ix} {ev} d={d2.decks[day2Deck]} />
  {/if}
{/if}

<style>
  .note { margin: 10px 0 4px; }
  .ph { display: flex; justify-content: space-between; align-items: center; gap: 12px; flex-wrap: wrap; margin-bottom: 8px; }
  .ph h2 { margin: 0; }
  p.note:not(.muted) { border-left: 3px solid var(--accent); padding-left: 10px; }
  .head { margin-bottom: 20px; display: grid; gap: 6px; }
  .pages { display: flex; gap: 24px; border-bottom: 1px solid var(--line); margin-bottom: 20px; }
  .pages a { text-decoration: none; color: var(--muted); padding: 10px 0; font-weight: 500; }
  .pages a.on { color: var(--ink); box-shadow: inset 0 -2px var(--accent); }
  .pages a:hover { color: var(--ink); }
  .fmt { margin: 0; font-size: 18px; }
  .layout { display: grid; grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr); gap: 16px; align-items: start; }
  @media (max-width: 900px) { .layout { grid-template-columns: 1fr; } }
  .col { display: grid; gap: 16px; }
  .face { transform-origin: 50% 50%; }
  /* the Day 2 field can run to 200+ rows: it scrolls inside the panel so the page's two columns stay level */
  .d2list { max-height: min(760px, 78vh); overflow: auto; overscroll-behavior: contain; margin: 0 -4px; padding: 0 4px; }
  .d2list thead th { position: sticky; top: 0; background: var(--raise); z-index: 1; box-shadow: inset 0 -1px var(--line); }
  .faces button { font-weight: 600; }
  .fam { margin: 12px 0 8px; }
  .decks { line-height: 1.9; }
  tr.beyond td { padding-top: 18px; border-bottom: 1px solid var(--line); }
  .grp { display: inline-flex; align-items: center; gap: 6px; flex-wrap: wrap; }
  .sep { margin: 0 8px; }
  .sym { display: inline-flex; padding: 2px 3px; border-radius: 6px; text-decoration: none; }
  .sym:hover, .sym:focus-visible { background: var(--bg); box-shadow: inset 0 0 0 1px var(--line); }
  .name { text-decoration: none; margin-left: 2px; }
  .name:hover { text-decoration: underline; text-decoration-color: var(--accent); }
  .fmt { margin-left: 2px; }
  .mt { margin-top: 14px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
  .list { margin: 6px 0 0; }
  .tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0; }
  @media (max-width: 600px) { .hide-sm { display: none; } }
</style>
