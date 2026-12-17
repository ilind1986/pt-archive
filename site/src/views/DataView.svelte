<script>
  // The data API: what it holds, where it lives, how to use it. Reads api/v1/index.json so the numbers stay true.
  let api = $state.raw(null), err = $state(null);
  fetch('./api/v1/index.json').then((r) => r.json()).then((a) => (api = a)).catch((e) => (err = e.message));
  const base = new URL('./api/v1/', location.href.split('#')[0]).href;
  const mb = (b) => (b >= 1e6 ? `${(b / 1e6).toFixed(1)} MB` : `${Math.max(1, Math.round(b / 1e3))} KB`);
  const BULK = {
    'spikeweaver.sqlite.gz': 'Everything in one SQLite database',
    'events.csv': 'Events',
    'decks.csv.gz': 'Decks, one row each, with source and checks',
    'deck_cards.csv.gz': 'Every card of every deck',
    'standings.csv': 'Top 8 standings',
    'players.csv': 'Players',
    'cards.csv': 'Cards that appear in a deck',
  };
</script>

<article class="data">
  <h1>Data</h1>
  <p class="lede">
    Everything in this archive is free to download: events, standings, Top 8 brackets, and every published decklist
    we could recover, each with its source. Static files, no key, no sign-up.
  </p>

  {#if err}<p>Couldn't load the API index ({err}).</p>
  {:else if !api}<p class="muted">Loading…</p>
  {:else}
    <dl class="figures">
      <div><dt>{api.counts.events}</dt><dd>events</dd></div>
      <div><dt>{api.counts.decks.toLocaleString()}</dt><dd>decklists<span class="small muted">{api.counts.top8_and_playoff_decks.toLocaleString()} Top 8, {api.counts.day2_decks.toLocaleString()} Day 2</span></dd></div>
      <div><dt>{api.counts.players.toLocaleString()}</dt><dd>players{#if api.counts.players_with_decks != null && api.counts.players_with_decks < api.counts.players}<span class="small muted">{(api.counts.players - api.counts.players_with_decks).toLocaleString()} of them are Top 8 finishers whose decks weren't archived</span>{/if}</dd></div>
    </dl>

    <section class="panel">
      <h2>Bulk downloads</h2>
      <p class="small muted">For analysis, start here. The SQLite file has every table below, indexed.</p>
      <table class="small">
        <tbody>
          {#each Object.keys(BULK).filter((k) => api.bulk_bytes[k]) as k (k)}
            <tr><td><a href="./api/v1/bulk/{k}" download>{k}</a></td><td>{BULK[k]}</td><td class="num muted">{mb(api.bulk_bytes[k])}</td></tr>
          {/each}
        </tbody>
      </table>
      <details>
        <summary>Example: the two most-played cards in Top 8 decks, by decade</summary>
        <pre><code>gunzip spikeweaver.sqlite.gz
sqlite3 spikeweaver.sqlite "
SELECT decade, name, decks FROM (
  SELECT substr(e.date, 1, 3) || '0s' AS decade, c.name, count(DISTINCT c.deck_id) AS decks,
         row_number() OVER (PARTITION BY substr(e.date, 1, 3) ORDER BY count(DISTINCT c.deck_id) DESC) AS n
  FROM deck_cards c JOIN decks d ON d.id = c.deck_id JOIN events e ON e.id = d.event_id
  WHERE d.stage != 'day2' AND c.section = 'main'
    AND c.name NOT IN ('Island', 'Swamp', 'Mountain', 'Forest', 'Plains')
  GROUP BY decade, c.name)
WHERE n &lt;= 2"</code></pre>
      </details>
    </section>

    <section class="panel">
      <h2>JSON endpoints</h2>
      <p class="small muted">Base URL <code>{base}</code></p>
      <table class="small">
        <tbody>
          <tr><td><code>events.json</code></td><td>Every event</td></tr>
          <tr><td><code>events/{'{event_id}'}.json</code></td><td>One event: formats, standings, bracket, its decks</td></tr>
          <tr><td><code>events/{'{event_id}'}/decks.json</code></td><td>Every published deck of the event, with cards</td></tr>
          <tr><td><code>players.json</code></td><td>Every player, with their Top 8s</td></tr>
          <tr><td><a href="./api/v1/openapi.json"><code>openapi.json</code></a></td><td>OpenAPI 3.1 description</td></tr>
        </tbody>
      </table>
      <details>
        <summary>Example request</summary>
        <pre><code>curl {base}events/2026-world-championship/decks.json</code></pre>
      </details>
    </section>

    <section class="panel">
      <h2>Good to know</h2>
      <ul class="small">
        <li><b>Deck ids</b> look like <code>2026-world-championship/stefan-schutz/standard</code>, and stay the same between updates. Cards use Scryfall oracle ids, so you can join Scryfall's own data.</li>
        <li><b>Stage</b>: <code>top8</code> is the playoff deck, <code>swiss</code> a Top 8 player's deck from another format played in the Swiss rounds, <code>day2</code> a published Day 2 list.</li>
        <li><b>Problems</b> lists the checks a deck fails, such as impossible card counts. Lists are kept as their source published them, not corrected.</li>
        <li><b>Sources</b>: {Object.entries(api.sources).map(([s, n]) => `${s} (${n.toLocaleString()})`).join(', ')}. Every deck links to its own.</li>
        <li>Updated {api.generated} · version {api.version}. Please cache what you fetch.</li>
      </ul>
      <p class="small"><b>Licence:</b> <a href={api.licence.url} target="_blank" rel="noopener">{api.licence.name}</a>. {api.licence.note}</p>
      <p class="small muted">Please credit: {api.licence.attribution}</p>
    </section>
  {/if}
</article>

<style>
  .data { max-width: 860px; }
  .lede { max-width: 62ch; margin-bottom: 20px; }
  .figures { display: grid; grid-template-columns: repeat(3, 1fr); gap: 1px; margin: 0 0 16px; background: var(--line); border-radius: var(--radius); overflow: hidden; }
  .figures div { background: var(--panel); padding: 16px 18px; }
  dt { font-size: 30px; font-weight: 700; line-height: 1; font-variant-numeric: tabular-nums; }
  dd { margin: 6px 0 0; display: grid; }
  section { margin-bottom: 16px; }
  table { width: 100%; border-collapse: collapse; }
  td { padding: 6px 8px 6px 0; border-top: 1px solid var(--line); vertical-align: top; }
  .num { text-align: right; font-variant-numeric: tabular-nums; white-space: nowrap; }
  details { margin-top: 12px; }
  summary { cursor: pointer; color: var(--accent); font-size: 13px; }
  pre { overflow-x: auto; background: var(--bg); padding: 12px; border-radius: 6px; font-size: 12px; }
  ul { padding-left: 18px; display: grid; gap: 6px; }
  code { font-size: 0.92em; }
</style>
