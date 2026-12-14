<script>
  // {2}{W}{U} -> small round pips. Generic/hybrid symbols show their text.
  let { cost = '' } = $props();
  const COLORS = new Set(['W', 'U', 'B', 'R', 'G']);
  const syms = $derived([...(cost || '').matchAll(/\{([^}]+)\}/g)].map((m) => m[1]));
</script>
<span class="mana" aria-label={cost}>
  {#each syms as s, i (i)}
    {#if COLORS.has(s)}<span class="pip c" style:--pip="var(--{s})"></span>{:else}<span class="pip">{s}</span>{/if}
  {/each}
</span>
<style>
  .mana { display: inline-flex; gap: 2px; vertical-align: -2px; }
  .pip {
    width: 15px; height: 15px; border-radius: 50%; font-size: 10px; font-weight: 600; line-height: 15px;
    text-align: center; background: var(--C); color: #1c1c1a;
  }
  .pip.c { background: var(--pip); box-shadow: inset 0 0 0 1px rgb(0 0 0 / .15); }
</style>
