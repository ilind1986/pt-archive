<script>
  import { href } from '../lib/router.svelte.js';
  import { KOFI, LINKTREE } from '../lib/site.js';
  let { ix } = $props();
  const SPIKE_WEAVER = '7776b2dd-5795-458d-81da-54fed22d5ee2';
  const card = $derived(ix?.cards[SPIKE_WEAVER]);
</script>

<div class="about">
  <article>
    <h1>About</h1>
    <p class="lede">
      Hi. I’m Isaac (or Tharpa). Inspired by the return of the
      <a href="https://magic.gg/news/announcing-the-magic-pro-tour-hall-of-fame-2026-class" target="_blank" rel="noopener">Pro Tour Hall of Fame in 2026</a>,
      I created Spike Weaver to help lovers of the game to explore and appreciate the 30+ years of strategic thinking
      epitomized at the highest level of play in our game.
    </p>

    <div class="cards">
      <a class="card kofi" href={KOFI} target="_blank" rel="noopener">
        <b>Support the project</b>
        <span>If this archive is useful to you, you can tip me on Ko-fi. It keeps the data growing.</span>
        <span class="go">Buy me a coffee →</span>
      </a>
      <a class="card" href={LINKTREE} target="_blank" rel="noopener">
        <b>Get in touch</b>
        <span class="wave" aria-hidden="true">👋</span>
        <span class="go">linktr.ee/isaaclinder →</span>
      </a>
    </div>
  </article>

  {#if card?.img}
    <a class="art" href={href('card/' + SPIKE_WEAVER)} title="Spike Weaver in the archive">
      <img src={card.img} alt="Spike Weaver, the Magic card this site is named after" width="488" height="680" />
    </a>
  {/if}
</div>

<style>
  .about { display: grid; grid-template-columns: minmax(0, 1fr) minmax(220px, 320px); gap: 48px; align-items: start; }
  @media (max-width: 760px) { .about { grid-template-columns: 1fr; } .art { order: -1; max-width: 220px; } }
  article { max-width: 68ch; }
  .lede { font-size: 21px; line-height: 1.45; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 240px), 1fr)); gap: 12px; margin: 28px 0; }
  .card {
    display: grid; gap: 6px; align-content: start; padding: 18px; border-radius: var(--radius); background: var(--panel);
    text-decoration: none; border: 1px solid transparent; transition: transform .15s, box-shadow .15s, border-color .15s;
  }
  .card:hover { transform: translateY(-2px); box-shadow: var(--shadow); border-color: var(--line); }
  .card span { color: var(--muted); }
  .card .go { color: var(--accent); font-weight: 600; margin-top: 4px; }
  .kofi .go { color: #4b7fd6; }
  .wave { font-size: 28px; line-height: 1.2; }
  .art { display: block; transition: transform .2s; }
  .art:hover { transform: rotate(-1.5deg) translateY(-2px); }
  .art img { width: 100%; height: auto; border-radius: 4.75% / 3.5%; box-shadow: var(--shadow); display: block; }
</style>
