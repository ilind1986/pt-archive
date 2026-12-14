<script>
  // {2}{W}{U/P} -> the official mana symbols (Scryfall's symbol SVGs; used under the Fan Content Policy).
  // Scryfall names its files by the symbol with the slash removed: {W/U} -> WU.svg, {2/W} -> 2W.svg.
  let { cost = '', size = 16 } = $props();
  const syms = $derived([...(cost || '').matchAll(/\{([^}]+)\}/g)].map((m) => m[1]));
  const src = (s) => `https://svgs.scryfall.io/card-symbols/${s.replace(/\//g, '').replace('½', 'HALF')}.svg`;
</script>
<span class="mana" role="img" aria-label={cost}>
  {#each syms as s, i (i)}
    <img src={src(s)} alt="" width={size} height={size} loading="lazy" decoding="async" />
  {/each}
</span>
<style>
  .mana { display: inline-flex; gap: 2px; vertical-align: -3px; flex: none; }
  img { display: block; border-radius: 50%; box-shadow: -0.5px 1px 0 rgb(0 0 0 / .35); }
</style>
