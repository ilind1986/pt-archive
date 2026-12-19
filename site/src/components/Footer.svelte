<script>
  import { href } from '../lib/router.svelte.js';
  import { SITE_NAME, KOFI } from '../lib/site.js';
  import { tip } from '../lib/kofi.js';
</script>
<footer>
  <div class="wrap grid">
    <figure>
      <blockquote>“That event took place 20 years ago this February, and it had a profound effect on what we thought of as tournament Magic.”</blockquote>
      <figcaption class="small muted">
        Brian David-Marshall, <a href="https://magic.wizards.com/en/news/feature/oral-history-first-pro-tour-2016-12-22" rel="noopener">An Oral History of the First Pro Tour</a> (2016).
        Dedicated to <a href="https://mtg.wiki/page/Skaff_Elias" rel="noopener">Skaff Elias</a> &amp; <a href="https://mtg.wiki/page/Brian_David-Marshall" rel="noopener">BDM</a>.
      </figcaption>
    </figure>
    <div class="meta small muted">
      <nav class="links">
        <a href={href('about')}>About</a>
        <a href={href('data')}>Data &amp; API</a>
        <a href={href('audit')}>Audit</a>
        <a href={href('references')}>References &amp; tributes</a>
        <a href={KOFI} target="_blank" rel="noopener" onclick={tip}>Support me on Ko-fi</a>
      </nav>
      <p>
        Decklists and standings from <a href="https://mtg.wiki" rel="noopener">MTG Wiki</a>,
        <a href="https://mtgtop8.com" rel="noopener">MTGTop8</a>, <a href="https://magic.gg" rel="noopener">magic.gg</a> and the coverage they cite, linked from every deck.
        Card data and images from <a href="https://scryfall.com" rel="noopener">Scryfall</a>.
      </p>
      <p>
        {SITE_NAME} is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards.
        Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.
      </p>
    </div>
  </div>
</footer>
<style>
  footer { border-top: 1px solid var(--line); padding: 24px 0 28px; background: var(--panel); }
  .grid { display: grid; grid-template-columns: minmax(0, 1.1fr) minmax(0, 1fr); gap: 16px 48px; align-items: start; }
  @media (max-width: 800px) { .grid { grid-template-columns: 1fr; } }
  figure { margin: 0; }
  blockquote { margin: 0 0 6px; font-size: 18px; line-height: 1.35; letter-spacing: -0.01em; }
  .meta p { margin: 8px 0 0; line-height: 1.45; }
  .links { display: flex; flex-wrap: wrap; gap: 4px 18px; }
  .links a { color: var(--ink); text-decoration: none; font-weight: 500; }
  .links a:hover { color: var(--accent); }
</style>
