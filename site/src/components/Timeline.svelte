<script>
  // A radio-dial tuning strip: one column per year, one tick per event.
  // Arrow keys step a year; hovering (or focusing) a year opens a dropdown of its events, each linking to its page.
  import { go, href } from '../lib/router.svelte.js';
  import { cost } from '../lib/colors.js';
  import Mana from './Mana.svelte';
  let { ix, selected } = $props();
  const first = ix.years[0], last = Math.max(...ix.years);
  const years = Array.from({ length: last - first + 1 }, (_, i) => first + i);
  const byYear = Object.groupBy(ix.events, (e) => e.year);
  let strip;
  let tip = $state(null); // { y, x, top }

  $effect(() => {
    const el = selected && strip?.querySelector(`[data-y="${selected}"]`);
    el?.scrollIntoView({ inline: 'center', block: 'nearest', behavior: 'smooth' });
  });

  function key(e) {
    const cur = selected ?? first - 1;
    if (e.key === 'ArrowRight' && cur < last) { go('year/' + (cur + 1)); e.preventDefault(); }
    if (e.key === 'ArrowLeft' && cur > first) { go('year/' + (cur - 1)); e.preventDefault(); }
    if (e.key === 'Escape') tip = null;
  }
  // the dropdown stays open while the pointer travels from the year down into it
  let closing;
  const keep = () => clearTimeout(closing);
  const hide = () => { keep(); closing = setTimeout(() => (tip = null), 180); };
  function show(y, el) {
    if (matchMedia('(hover: none)').matches) return;
    keep();
    const r = el.getBoundingClientRect();
    tip = { y, x: Math.min(Math.max(12, r.left + r.width / 2 - 140), innerWidth - 292), top: r.bottom + 6 };
  }
</script>

<div class="dial" role="toolbar" aria-label="Years" tabindex="0" onkeydown={key}>
  <div class="strip" bind:this={strip} onscroll={() => (tip = null)}>
    {#each years as y (y)}
      {@const evs = byYear[y] ?? []}
      {@const covered = evs.some((e) => e.covered)}
      <button data-y={y} class="year" class:on={y === selected} class:covered class:dense={evs.length > 7} style:--n={evs.length} onclick={() => go('year/' + y)}
        onmouseenter={(e) => show(y, e.currentTarget)} onmouseleave={hide}
        onfocus={(e) => show(y, e.currentTarget)} onblur={hide}
        aria-current={y === selected ? 'true' : undefined} aria-label="{y}: {evs.length} events">
        <span class="ticks">
          {#each evs as e (e.id)}<i class:worlds={e.kind === 'worlds'} class:has={e.covered}></i>{/each}
        </span>
        <span class="label">{y}</span>
      </button>
    {/each}
  </div>
</div>

{#if tip}
  {@const evs = (byYear[tip.y] ?? []).toSorted((a, b) => a.date.localeCompare(b.date))}
  <nav class="tip" style:left="{tip.x}px" style:top="{tip.top}px" aria-label="{tip.y} events"
    onmouseenter={keep} onmouseleave={hide} onfocusin={keep} onfocusout={hide}>
    <div class="head"><b>{tip.y}</b><span class="muted small">{evs.length} {evs.length === 1 ? 'event' : 'events'}</span></div>
    {#each evs as e (e.id)}
      <a class="ev" href={href('event/' + e.id)} onclick={() => (tip = null)}>
        <span class="name small">{e.name.replace(/^\d{4} /, '')}</span>
        <span class="syms">
          {#each e.win ?? [] as w, k (w.i)}
            {#if k}<span class="muted small">/</span>{/if}
            <Mana cost={cost(w.c || 'C')} size={15} />
          {:else}
            <span class="muted small" title="Winning list not archived yet">–</span>
          {/each}
        </span>
      </a>
    {/each}
  </nav>
{/if}

<style>
  .dial { background: var(--panel); border-bottom: 1px solid var(--line); position: sticky; top: 0; z-index: 10; }
  .strip {
    display: flex; overflow-x: auto; scroll-snap-type: x proximity; scrollbar-width: none;
    padding: 12px max(20px, calc(50vw - 600px)) 10px;
  }
  .strip::-webkit-scrollbar { display: none; }
  .year {
    flex: none; width: max(64px, calc(var(--n, 0) * 5px + 44px)); scroll-snap-align: center; background: none; border: 0; padding: 0;
    display: grid; justify-items: center; gap: 6px; color: var(--muted); position: relative;
    border-left: 1px solid var(--line);
  }
  .ticks { display: flex; gap: 3px; height: 26px; align-items: flex-end; }
  .ticks i { width: 3px; height: 14px; background: var(--line); border-radius: 2px; transition: background .15s, height .15s; }
  .ticks i.has { background: var(--muted); height: 20px; }
  .ticks i.worlds { height: 26px; }
  /* a crowded year (2020 had 12 events): thinner ticks, and at least 22px of air on each side */
  .year.dense .ticks i { width: 2px; }
  .label { font-size: 13px; font-weight: 500; }
  .year.covered .label { color: var(--ink); }
  .year:hover .ticks i { background: var(--ink); }
  .year.on .label { color: var(--accent); font-weight: 700; }
  .year.on .ticks i { background: var(--accent); }
  .tip {
    position: fixed; z-index: 40; width: 280px; max-height: 70vh; overflow: auto;
    background: var(--raise); border: 1px solid var(--line); border-radius: var(--radius); box-shadow: var(--shadow);
    padding: 10px 12px; animation: pop .12s ease-out;
  }
  @keyframes pop { from { opacity: 0; transform: translateY(-4px); } }
  .head { display: flex; justify-content: space-between; align-items: baseline; margin-bottom: 4px; }
  .ev {
    display: flex; justify-content: space-between; align-items: center; gap: 12px; padding: 6px 8px; margin: 0 -8px;
    border-top: 1px solid var(--line); color: var(--ink); text-decoration: none; border-radius: 6px;
  }
  .ev:hover, .ev:focus-visible { background: var(--bg); }
  .ev:hover .name { text-decoration: underline; text-underline-offset: 2px; }
  .syms { display: inline-flex; gap: 6px; align-items: center; flex: none; }
</style>
