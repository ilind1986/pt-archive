<script>
  import FormatLabel from '../components/FormatLabel.svelte';
  import { loadEvent, fmtDate, ordinal, TYPES } from '../lib/data.js';
  import { href, go } from '../lib/router.svelte.js';
  import FamilyBar from '../components/FamilyBar.svelte';
  import Bracket from '../components/Bracket.svelte';
  import CardName from '../components/CardName.svelte';
  import DeckDrawer from '../components/DeckDrawer.svelte';
  import PoolView from '../components/PoolView.svelte';
  let { ix, id, deck = null, tab: page = 'top8' } = $props();

  let ev = $state.raw(null), err = $state(null);
  $effect(() => {
    ev = null; err = null;
    loadEvent(id).then((d) => (ev = d)).catch((e) => (err = e.message));
  });

  // playoff decks first, then what the player ran in the Swiss rounds
  const decksByPlace = $derived(ev ? Object.groupBy([...ev.decks].sort((a, b) => (a.stage === 'swiss') - (b.stage === 'swiss')), (d) => d.placing) : {});
  const stageLabel = (d) => `${d.stage === 'swiss' ? 'Swiss' : 'Top ' + (ev.cut || 8)} · ${d.type === 'limited' ? 'Draft' : TYPES[d.type] ?? d.format}`;
  const mixed = $derived(ev ? ev.decks.some((d) => d.stage === 'swiss') : false);
  const deckOf = (pid) => ix.decks.find((d) => d.e === id && d.pid === pid);
  let tab = $state('all');
</script>

{#if err}<p>Couldn't load this event ({err}).</p>
{:else if !ev}<p class="muted">Loading…</p>
{:else}
  <header class="head">
    <span class="muted">{fmtDate(ev.date)} · {ev.location}{ev.players ? ` · ${ev.players} players` : ''}</span>
    <h1>{ev.name}</h1>
    <p class="fmt"><FormatLabel label={ev.format_label} cut={ev.cut} /> · won by <b>{ev.winner}</b></p>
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
        {#if ev.playoff_unpublished}
          <p class="note small">The Top {ev.cut || 8} was played in {ev.playoff}, and those decks were never published. Shown here: the decks these players ran in the Swiss rounds.</p>
        {:else if mixed}
          <p class="note small muted">Each player's Top {ev.cut || 8} deck comes first, then the {ev.decks.some((d) => d.stage === 'swiss' && d.type === 'limited') ? 'decks' : 'Constructed decks'} they played in the Swiss rounds.</p>
        {/if}
        <div class="scroll">
          <table>
            <thead><tr><th>Place</th><th>Player</th><th>Deck</th><th class="hide-sm">List</th></tr></thead>
            <tbody>
              {#each ev.standings as s (s.place + s.player)}
                {@const ds = decksByPlace[s.place] ?? []}
                <tr class:link={ds.length > 0} onclick={() => ds.length && go(`event/${id}/deck/${ds[0].i}`)}>
                  <td>{ordinal(s.place)}</td>
                  <td><a href={href('player/' + (ds[0]?.player_id ?? ''))} onclick={(e) => e.stopPropagation()}>{s.player}</a></td>
                  <td>
                    {#each ds as d (d.i)}
                      <a class="deck" href={href(`event/${id}/deck/${d.i}`)} onclick={(e) => e.stopPropagation()}>
                        <i class="dot fam-{d.family}"></i><span>{d.archetype ?? (d.type === 'limited' ? 'Draft deck' : 'Decklist')}{#if mixed || ds.length > 1}<span class="muted small"> · {stageLabel(d)}</span>{/if}</span>
                      </a>
                    {:else}<span class="muted">{s.archetype && !s.archetype.startsWith('|') ? s.archetype : '—'}</span>{/each}
                  </td>
                  <td class="hide-sm">{#each ds as d (d.i)}<span class="fid {d.fidelity}">{d.fidelity}</span> {:else}<span class="small muted">not found</span>{/each}</td>
                </tr>
              {/each}
            </tbody>
          </table>
        </div>
      </div>

    </div>

    <aside class="col">
      {#each ev.formats as f (f.label)}
        <div class="panel">
          <h2>{f.label}</h2>
          {#if f.note}<p class="small muted">{f.note}</p>{/if}
          {#if f.sets.length}
            <h3 class="mt">Legal sets</h3>
            <div class="chips">{#each f.sets as s (s.code)}<span class="chip" title={s.code.toUpperCase()}>{s.name}</span>{/each}</div>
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

      {#if ev.top_cards}
        <div class="panel">
          <h2>Most-played cards</h2>
          <div class="tabs">
            {#each [['all', 'All'], ['creatures', 'Creatures'], ['spells', 'Spells'], ['lands', 'Lands']] as [k, l] (k)}
              <button class="chip" class:on={tab === k} onclick={() => (tab = k)}>{l}</button>
            {/each}
          </div>
          <table class="small">
            <thead><tr><th>Card</th><th>Copies</th><th>Decks</th></tr></thead>
            <tbody>
              {#each ev.top_cards[tab].slice(0, 12) as c (c.oid)}
                <tr><td><CardName {ix} oid={c.oid} name={c.name} /></td><td>{c.copies}</td><td>{Math.round(c.share * 100)}%</td></tr>
              {/each}
            </tbody>
          </table>
          <p class="small muted">Main decks of the constructed Top 8 lists in this archive.</p>
        </div>
      {/if}
    </aside>
  </section>
  {#if ev.bracket.length}
    <section class="panel bracket"><h2>Bracket</h2><div class="mt"><Bracket matches={ev.bracket} {deckOf} /></div></section>
  {/if}

  {/if}

  {#if deck !== null && ev.decks[deck]}
    <DeckDrawer {ix} {ev} d={ev.decks[deck]} />
  {/if}
{/if}

<style>
  .note { margin: 10px 0 4px; }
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
  .bracket { margin-top: 16px; }
  .fam { margin: 12px 0 8px; }
  .deck { display: flex; align-items: baseline; gap: 8px; text-decoration: none; padding: 1px 0; }
  .deck .dot { transform: translateY(-1px); }
  .deck:hover { text-decoration: underline; text-decoration-color: var(--accent); }
  .mt { margin-top: 14px; }
  .chips { display: flex; flex-wrap: wrap; gap: 6px; margin: 8px 0; }
  .list { margin: 6px 0 0; }
  .tabs { display: flex; gap: 6px; flex-wrap: wrap; margin: 12px 0; }
  @media (max-width: 600px) { .hide-sm { display: none; } }
</style>
