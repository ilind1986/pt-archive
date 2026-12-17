<script>
  // A sortable column header: the label is the button; a small arrow shows on hover and stays on the sorted column.
  let { s, k, label, cls = '' } = $props();
  const on = $derived(s.key === k);
  const next = $derived(!on ? 'ascending' : s.dir === 1 ? 'descending' : 'the default order');
</script>
<th class={cls} aria-sort={on ? (s.dir === 1 ? 'ascending' : 'descending') : undefined}>
  <button class="sort" class:on onclick={() => s.toggle(k)} title="Sort by {label}: {next}">{label}<span class="car" aria-hidden="true">{on && s.dir === -1 ? '↓' : '↑'}</span></button>
</th>
<style>
  .sort { all: unset; cursor: pointer; display: inline-flex; align-items: baseline; gap: 3px; white-space: nowrap; }
  .sort:focus-visible { outline: 2px solid var(--accent); outline-offset: 2px; border-radius: 2px; }
  .car { font-size: 11px; opacity: 0; transition: opacity .12s; }
  .sort:hover .car, .sort:focus-visible .car { opacity: .45; }
  .sort.on { color: var(--ink); }
  .sort.on .car { opacity: 1; }
</style>
