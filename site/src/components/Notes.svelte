<script>
  // Facts about whatever's on screen, kept quiet: the first one as a single line, the rest behind "+N more".
  import { loadNotes } from '../lib/data.js';
  import { href } from '../lib/router.svelte.js';
  let { kind, id } = $props();  // kind: 'cards' | 'decks' | 'events'
  let items = $state([]);
  let open = $state(false);
  $effect(() => {
    const k = id;
    items = []; open = false;
    loadNotes().then((n) => { if (k === id) items = n[kind]?.[k] ?? []; });
  });
</script>

{#if items.length}
  <aside class="notes" aria-label="Notes">
    <ul>
      {#each open ? items : items.slice(0, 1) as n, i (i)}
        <li>{n.t}{#if n.href} <a href={href(n.href)} aria-label="See the deck">→</a>{/if}</li>
      {/each}
    </ul>
    {#if items.length > 1}
      <button class="more" aria-expanded={open} onclick={() => (open = !open)}>{open ? 'Fewer notes' : `+${items.length - 1} more`}</button>
    {/if}
  </aside>
{/if}

<style>
  .notes { border-left: 2px solid var(--line); padding: 2px 0 2px 12px; margin: 12px 0; font-size: 14px; color: var(--muted); max-width: 70ch; }
  ul { list-style: none; margin: 0; padding: 0; display: grid; gap: 6px; }
  li { line-height: 1.45; }
  a { text-decoration: none; }
  .more { background: none; border: 0; padding: 4px 0 0; min-height: 28px; color: var(--accent); font-size: 13px; cursor: pointer; }
</style>
