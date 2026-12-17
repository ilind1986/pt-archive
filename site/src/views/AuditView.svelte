<script>
  // The audit: lists that fail the archive's checks, and what's still missing. Built by scripts/build_api.py.
  import { href } from '../lib/router.svelte.js';
  let a = $state.raw(null), err = $state(null);
  fetch('./data/audit.json').then((r) => r.json()).then((x) => (a = x)).catch((e) => (err = e.message));
  const label = (r) => (/\d{4}/.test(r.event ?? '') ? r.event : `${r.e.slice(0, 4)} ${r.event ?? r.e}`);
  const byEvent = (rows) => Object.entries(Object.groupBy(rows, label));
  const stage = (s) => (s === 'day2' ? 'Day 2' : s === 'swiss' ? 'Swiss' : 'Top 8');
</script>

<h1>Audit</h1>
<p class="muted lede">What to check by hand, and what's still missing. Lists are kept as their source published them until someone fixes them in <code>data/</code>.</p>

{#if err}<p>Couldn't load the audit ({err}).</p>
{:else if !a}<p class="muted">Loading…</p>
{:else}
  <dl class="figures">
    <div><dt>{a.flagged.length}</dt><dd>lists fail a check</dd></div>
    <div><dt>{a.short_top8.length}</dt><dd>Top 8s missing lists</dd></div>
    <div><dt>{a.partial.length}</dt><dd>Top 8 lists incomplete</dd></div>
    <div><dt>{a.no_day2.length}</dt><dd>events with no Day 2 lists</dd></div>
  </dl>

  <section class="panel">
    <h2>Lists that fail a check</h2>
    <p class="small muted">Unread card names, more than four copies of a card, or a main deck under 40. They're left out of the site's facts and the Almanac until fixed. Suggestions are guesses: check them against the source.</p>
    {#each byEvent(a.flagged) as [ev, rows] (ev)}
      <details>
        <summary><b>{ev}</b> <span class="muted">{rows.length} {rows.length === 1 ? 'list' : 'lists'}</span></summary>
        <table class="small">
          <tbody>
            {#each rows as r (r.id)}
              <tr>
                <td class="who"><a href={href(r.href)}>{r.player}</a> <span class="muted">{stage(r.stage)}</span></td>
                <td>
                  {#each r.problems as p (p)}<div>{p}{#if r.suggest[p.replace(/^unread card: (.+) \((main|side)\)$/, '$1')]}<span class="hint"> · {r.suggest[p.replace(/^unread card: (.+) \((main|side)\)$/, '$1')]}</span>{/if}</div>{/each}
                </td>
                <td class="src">{#if r.source_url}<a href={r.source_url} target="_blank" rel="noopener">source ↗</a>{/if}</td>
              </tr>
            {/each}
          </tbody>
        </table>
      </details>
    {/each}
  </section>

  <section class="panel">
    <h2>Top 8s missing lists</h2>
    <p class="small muted">Events where fewer Top 8 lists survive than there were Top 8 players.</p>
    <table class="small">
      <tbody>
        {#each a.short_top8 as r (r.e)}
          <tr><td><a href={href('event/' + r.e)}>{r.event}</a> <span class="muted">{r.year}</span></td><td class="num">{r.have} of {r.cut}</td>
            <td class="src">{#if r.source_url}<a href={r.source_url} target="_blank" rel="noopener">source ↗</a>{/if}</td></tr>
        {/each}
      </tbody>
    </table>
  </section>

  <section class="panel">
    <h2>Incomplete Top 8 lists</h2>
    <p class="small muted">Lists marked partial or main deck only: some of the 75 cards were never published, or haven't been found.</p>
    {#each byEvent(a.partial) as [ev, rows] (ev)}
      <details>
        <summary><b>{ev}</b> <span class="muted">{rows.length} {rows.length === 1 ? 'list' : 'lists'}</span></summary>
        <table class="small">
          <tbody>
            {#each rows as r (r.id)}
              <tr><td class="who"><a href={href(r.href)}>{r.player}</a></td><td class="muted">{r.fidelity}</td>
                <td class="src">{#if r.source_url}<a href={r.source_url} target="_blank" rel="noopener">source ↗</a>{/if}</td></tr>
            {/each}
          </tbody>
        </table>
      </details>
    {/each}
  </section>

  <section class="panel">
    <h2>Events with no Day 2 lists</h2>
    <p class="small muted">Multi-day events of more than 64 players for which no Day 2 decklists have been found. Most are from before coverage published whole fields.</p>
    <details>
      <summary>{a.no_day2.length} events</summary>
      <ul class="cols small">
        {#each a.no_day2 as r (r.e)}<li><a href={href('event/' + r.e)}>{r.event}</a> <span class="muted">{r.year}</span></li>{/each}
      </ul>
    </details>
  </section>
  <p class="small muted">Updated {a.generated}. Found a fix? <a href="https://github.com/ilind1986/pt-archive/issues" target="_blank" rel="noopener">Open an issue ↗</a> on the archive's GitHub repository, or send a pull request: card-name corrections go in <code>data/aliases.json</code>, and fixes to a single list in <code>data/deck_fixes.json</code>.</p>
{/if}

<style>
  .lede { max-width: 62ch; margin-bottom: 20px; }
  .figures { display: grid; grid-template-columns: repeat(4, 1fr); gap: 1px; margin: 0 0 16px; background: var(--line); border-radius: var(--radius); overflow: hidden; }
  @media (max-width: 700px) { .figures { grid-template-columns: 1fr 1fr; } }
  .figures div { background: var(--panel); padding: 16px 18px; }
  dt { font-size: 30px; font-weight: 700; line-height: 1; font-variant-numeric: tabular-nums; }
  dd { margin: 6px 0 0; }
  section { margin-bottom: 16px; }
  details { border-top: 1px solid var(--line); padding: 6px 0; }
  summary { cursor: pointer; min-height: 28px; display: flex; gap: 8px; align-items: baseline; }
  table { width: 100%; border-collapse: collapse; margin: 6px 0; }
  td { padding: 6px 10px 6px 0; border-top: 1px solid var(--line); vertical-align: top; }
  .who { width: 34%; }
  .src { text-align: right; white-space: nowrap; width: 1%; }
  .num { font-variant-numeric: tabular-nums; white-space: nowrap; }
  .hint { color: var(--muted); font-style: italic; }
  .cols { columns: 3 220px; padding-left: 18px; }
  .cols li { break-inside: avoid; margin-bottom: 4px; }
</style>
