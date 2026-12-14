<script>
  import { href } from '../lib/router.svelte.js';
</script>
<footer>
  <div class="wrap">
    <figure>
      <blockquote>“That event took place 20 years ago this February, and it had a profound effect on what we thought of as tournament Magic.”</blockquote>
      <figcaption class="small muted">
        Brian David-Marshall, on the first Pro Tour, in
        <a href="https://magic.wizards.com/en/news/feature/oral-history-first-pro-tour-2016-12-22" rel="noopener">An Oral History of the First Pro Tour</a> (2016)
      </figcaption>
    </figure>
    <p class="dedication">Dedicated to <a href="https://mtg.wiki/page/Brian_David-Marshall" rel="noopener">Brian David-Marshall</a>.</p>
    <p class="small muted">
      Decklists, standings and ban history: <a href="https://mtg.wiki" rel="noopener">MTG Wiki</a> and the original
      coverage it cites, linked from every deck. Card data and images: <a href="https://scryfall.com" rel="noopener">Scryfall</a>.
      <a href={href('references')}>All references and tributes →</a>
    </p>
    <p class="small muted">
      Pro Tour Archive is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards.
      Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.
    </p>
  </div>
</footer>
<style>
  footer { border-top: 1px solid var(--line); padding: 36px 0 48px; background: var(--panel); }
  figure { margin: 0 0 20px; max-width: 62ch; }
  blockquote { margin: 0 0 8px; font-size: 22px; line-height: 1.3; letter-spacing: -0.01em; }
  .dedication { font-size: 16px; margin: 0 0 16px; }
  p { max-width: 70ch; }
</style>
