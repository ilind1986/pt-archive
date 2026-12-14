<script>
  import { href } from '../lib/router.svelte.js';
  let { matches = [], deckOf } = $props();
  const rounds = $derived(['QF', 'SF', 'F'].map((r) => [r, matches.filter((m) => m.round === r)]).filter(([, ms]) => ms.length));
  const names = { QF: 'Quarterfinals', SF: 'Semifinals', F: 'Final' };
</script>

<div class="bracket scroll">
  {#each rounds as [r, ms] (r)}
    <div class="round">
      <h3 class="muted small">{names[r]}</h3>
      {#each ms as m, i (i)}
        <div class="match">
          {#each [[m.a, m.a_id, m.score_a], [m.b, m.b_id, m.score_b]] as [name, id, score] (id + name)}
            {@const d = deckOf(id)}
            <div class="side" class:win={m.winner === name}>
              <span class="who">
                {#if d}<a href={href(`event/${d.e}/deck/${d.i}`)}>{name}</a>{:else}{name}{/if}
                {#if d?.a}<span class="small muted arch">{d.a}</span>{/if}
              </span>
              <span class="score">{score ?? ''}</span>
            </div>
          {/each}
        </div>
      {/each}
    </div>
  {/each}
</div>

<style>
  .bracket { display: grid; grid-auto-flow: column; grid-auto-columns: minmax(220px, 1fr); gap: 16px; }
  .round { display: flex; flex-direction: column; justify-content: space-around; gap: 10px; }
  .match { background: var(--raise); border-radius: 8px; overflow: hidden; border: 1px solid var(--line); }
  .side { display: flex; justify-content: space-between; gap: 8px; padding: 6px 10px; }
  .side + .side { border-top: 1px solid var(--line); }
  .side.win { font-weight: 600; }
  .side.win .score { color: var(--accent); }
  .who { display: grid; }
  .who a { text-decoration: none; }
  .arch { font-weight: 400; }
</style>
