<script>
  // "Booster Draft, Standard†, Modern": mtg.wiki marks the playoff format with †. Show the label without the mark,
  // and name the playoff format on hover instead.
  let { label = '', cut = 8 } = $props();
  const parts = $derived(label.split(/([^,;()]+?)†/));
</script>

{#each parts as p, i (i)}{#if i % 2}<span class="po" title="The Top {cut || 8} was played in {p.trim()}" tabindex="0">{p}</span>{:else}{p}{/if}{/each}

<style>
  .po { text-decoration: underline dotted; text-decoration-color: var(--muted); text-underline-offset: 3px; cursor: help; }
</style>
