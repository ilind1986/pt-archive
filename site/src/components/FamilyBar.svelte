<script>
  // Stacked bar of strategy families (aggro, control, combo...) with an inline legend.
  let { families = [], legend = true } = $props();
  const total = $derived(families.reduce((a, f) => a + f.decks, 0));
</script>
{#if total}
  <div class="bar" role="img" aria-label={families.map((f) => `${f.family} ${f.decks}`).join(', ')}>
    {#each families as f (f.family)}<span class="fam-{f.family}" style:width="{(f.decks / total) * 100}%"></span>{/each}
  </div>
  {#if legend}
    <div class="legend small">
      {#each families as f (f.family)}<span><i class="dot fam-{f.family}"></i> {f.family} {f.decks}</span>{/each}
    </div>
  {/if}
{/if}
<style>
  .legend { display: flex; flex-wrap: wrap; gap: 4px 14px; margin-top: 8px; color: var(--muted); }
  .legend span { display: inline-flex; align-items: center; gap: 6px; }
</style>
