<script>
  // A card name that links to its page and shows the Scryfall image on hover.
  import { href } from '../lib/router.svelte.js';
  import { preview } from '../lib/preview.svelte.js';
  let { ix, oid, name } = $props();
  const card = $derived(oid ? ix.cards[oid] : null);

  function show(e) {
    if (!card?.img || matchMedia('(hover: none)').matches) return;
    const r = e.currentTarget.getBoundingClientRect();
    const left = r.right + 260 < innerWidth ? r.right + 12 : Math.max(8, r.left - 256);
    preview.img = card.img;
    preview.x = left;
    preview.y = Math.min(Math.max(8, r.top - 120), innerHeight - 350);
  }
  const hide = () => (preview.img = null);
</script>

{#if oid}
  <a href={href('card/' + oid)} onmouseenter={show} onmouseleave={hide} onfocus={show} onblur={hide} onclick={hide}>{name}</a>
{:else}
  <span class="unknown" title="Name in the source couldn't be matched to a card">{name}</span>
{/if}

<style>
  a { text-decoration: none; }
  a:hover { text-decoration: underline; text-decoration-color: var(--accent); }
  .unknown { color: var(--muted); font-style: italic; }
</style>
