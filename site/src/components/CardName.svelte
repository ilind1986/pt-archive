<script>
  // A card name that links to its page and shows the Scryfall image on hover.
  import { href } from '../lib/router.svelte.js';
  import { preview } from '../lib/preview.svelte.js';
  import { imgUrl } from '../lib/data.js';
  // img: Scryfall image key for a card that isn't in the archive's index (never in a Top 8 deck, e.g. banned on arrival)
  let { ix, oid, name, img = null } = $props();
  const card = $derived(oid ? ix.cards[oid] : null);
  const src = $derived(card?.img ?? (img ? imgUrl(img) : null));

  function show(e) {
    if (!src || matchMedia('(hover: none)').matches) return;
    const r = e.currentTarget.getBoundingClientRect();
    const left = r.right + 260 < innerWidth ? r.right + 12 : Math.max(8, r.left - 256);
    preview.img = src;
    preview.x = left;
    preview.y = Math.min(Math.max(8, r.top - 120), innerHeight - 350);
  }
  const hide = () => (preview.img = null);
</script>

{#if card}
  <a href={href('card/' + oid)} onmouseenter={show} onmouseleave={hide} onfocus={show} onblur={hide} onclick={hide}>{name}</a>
{:else if src}
  <a href={`https://scryfall.com/search?q=${encodeURIComponent(`!"${name}"`)}`} target="_blank" rel="noopener"
    title="Never in an archived Top 8 deck: opens on Scryfall" onmouseenter={show} onmouseleave={hide} onfocus={show} onblur={hide} onclick={hide}>{name}</a>
{:else}
  <span class="unknown" title="Name in the source couldn't be matched to a card">{name}</span>
{/if}

<style>
  a { text-decoration: none; }
  a:hover { text-decoration: underline; text-decoration-color: var(--accent); }
  .unknown { color: var(--muted); font-style: italic; }
</style>
