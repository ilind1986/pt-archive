<script>
  import { KOFI, LINKTREE } from '../lib/site.js';
  import { tip } from '../lib/kofi.js';
</script>

<div class="about">
  <article>
    <h1>About</h1>
    <p class="lede">
      Hi. I’m Isaac (or Tharpa). Inspired by the return of the
      <a href="https://magic.gg/news/announcing-the-magic-pro-tour-hall-of-fame-2026-class" target="_blank" rel="noopener">Pro Tour Hall of Fame in 2026</a>,
      I created Spike Weaver to help lovers of the game explore and appreciate the 30+ years of strategic thinking
      epitomized at the highest level of play in our game.
    </p>

    <div class="cards">
      <a class="card kofi" href={KOFI} target="_blank" rel="noopener" onclick={tip}>
        <b>Support the project</b>
        <span>If this archive is useful to you, you can tip me on Ko-fi. Thank you!</span>
        <span class="go">Buy me a coffee →</span>
      </a>
      <a class="card" href={LINKTREE} target="_blank" rel="noopener">
        <b>Get in touch <span class="wave" aria-hidden="true">👋</span></b>
        <span>Collaborations, corrections, or just to talk Magic.</span>
        <span class="go">linktr.ee/isaaclinder →</span>
      </a>
    </div>
  </article>

  <figure class="me">
    <img src="./img/isaac.webp" alt="Isaac as a kid, in a cap, goggle sunglasses and a patterned shirt" width="744" height="1074" />
  </figure>
</div>

<style>
  .about { display: grid; grid-template-columns: minmax(0, 1fr) minmax(220px, 320px); gap: 48px; align-items: start; }
  /* phones: one column, the photo between the intro and the cards */
  @media (max-width: 760px) {
    .about { grid-template-columns: 1fr; gap: 0; }
    article { display: contents; }
    .me { order: 1; max-width: 220px; margin: 8px 0 0 6px; }
    .cards { order: 2; }
  }
  article { max-width: 68ch; }
  .lede { font-size: 21px; line-height: 1.45; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap: 12px; margin: 28px 0; }
  .card {
    display: flex; flex-direction: column; gap: 6px; padding: 18px; border-radius: var(--radius); background: var(--panel);
    text-decoration: none; border: 1px solid transparent; transition: transform .15s, box-shadow .15s, border-color .15s;
  }
  .card:hover { transform: translateY(-2px); box-shadow: var(--shadow); border-color: var(--line); }
  .card span { color: var(--muted); }
  .card .go { color: var(--accent); font-weight: 600; margin-top: auto; padding-top: 4px; }
  .kofi .go { color: #4b7fd6; }
  .card .wave { color: inherit; }
  .me { margin: 0; padding: 10px 10px 34px; background: #fff; box-shadow: var(--shadow); transform: rotate(1.5deg); transition: transform .2s; }
  .me:hover { transform: rotate(0deg); }
  .me img { width: 100%; height: auto; display: block; }
</style>
