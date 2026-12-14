<script>
  // A radio-dial tuning strip: one column per year, one tick per event.
  // Drag/scroll sideways; arrow keys step a year; the needle marks the selected year.
  import { go } from '../lib/router.svelte.js';
  let { ix, selected } = $props();
  const first = ix.years[0], last = Math.max(...ix.years);
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const byYear = Object.groupBy(ix.events, (e) => e.year);
  let strip;

  $effect(() => {
    const el = selected && strip?.querySelector(`[data-y="${selected}"]`);
    el?.scrollIntoView({ inline: 'center', block: 'nearest', behavior: 'smooth' });
  });

  function key(e) {
    const cur = selected ?? first - 1;
    if (e.key === 'ArrowRight' && cur < last) { go('year/' + (cur + 1)); e.preventDefault(); }
    if (e.key === 'ArrowLeft' && cur > first) { go('year/' + (cur - 1)); e.preventDefault(); }
  }
</script>

<div class="dial" role="toolbar" aria-label="Years" tabindex="0" onkeydown={key}>
  <div class="strip" bind:this={strip}>
    {#each years as y (y)}
      {@const evs = byYear[y] ?? []}
      {@const covered = evs.some((e) => e.covered)}
      <button data-y={y} class="year" class:on={y === selected} class:covered onclick={() => go('year/' + y)}
        aria-current={y === selected ? 'true' : undefined} title="{evs.length} events{covered ? '' : ' · decklists not yet archived'}">
        <span class="ticks">
          {#each evs as e (e.id)}<i class:worlds={e.kind === 'worlds'} class:has={e.covered}></i>{/each}
        </span>
        <span class="label">{y}</span>
      </button>
    {/each}
  </div>
</div>

<style>
  .dial { background: var(--panel); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 10; }
  .strip {
    display: flex; overflow-x: auto; scroll-snap-type: x proximity; scrollbar-width: none;
    padding: 12px max(20px, calc(50vw - 600px)) 10px;
  }
  .strip::-webkit-scrollbar { display: none; }
  .year {
    flex: none; width: 64px; scroll-snap-align: center; background: none; border: 0; padding: 0;
    display: grid; justify-items: center; gap: 6px; color: var(--muted); position: relative;
    border-left: 1px solid var(--line);
  }
  .ticks { display: flex; gap: 3px; height: 26px; align-items: flex-end; }
  .ticks i { width: 3px; height: 14px; background: var(--line); border-radius: 2px; }
  .ticks i.has { background: var(--muted); height: 20px; }
  .ticks i.worlds { height: 26px; }
  .label { font-size: 13px; font-weight: 500; }
  .year.covered .label { color: var(--ink); }
  .year:hover .ticks i { background: var(--ink); }
  .year.on .label { color: var(--accent); font-weight: 700; }
  .year.on .ticks i { background: var(--accent); }
  .year.on::after {
    content: ''; position: absolute; top: -12px; bottom: -10px; left: 50%; width: 2px;
    background: var(--accent); opacity: .35; transform: translateX(-50%);
  }
</style>
