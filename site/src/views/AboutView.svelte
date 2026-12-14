<script>
  import { href } from '../lib/router.svelte.js';
  import { SITE_NAME, KOFI, LINKTREE } from '../lib/site.js';
</script>

<article>
  <h1>About</h1>
  <p class="lede">
    I wanted to create this project, inspired by the return of the Pro Tour Hall of Fame, to help track and explore
    30+ years of strategic thinking happening in the game.
  </p>
  <p>
    {SITE_NAME} collects every Pro Tour and World Championship Top 8 since 1996: the standings, the brackets, the
    exact decks, and the card pool that was legal on the day. It is built to answer questions like “how did control
    fare in 1998?” or “has this card ever made a Top 8?”, and every decklist links back to the source it came from.
    <a href={href('references')}>See all references and tributes</a>.
  </p>

  <h2>Why “Spike Weaver”</h2>
  <p>
    Spike is Magic’s name for the player who plays to win: the tournament grinder this archive is about.
    <a href={href('card/7776b2dd-5795-458d-81da-54fed22d5ee2')}>Spike Weaver</a>, a creature from Exodus, takes the
    counters it carries and hands them to other creatures. It made Brian Selden’s winning deck at the 1998 World
    Championships. Passing what you’ve learned along to the next player is what thirty years of Pro Tour play has done.
  </p>

  <div class="cards">
    <a class="card kofi" href={KOFI} target="_blank" rel="noopener">
      <b>Support the project</b>
      <span>If this archive is useful to you, you can tip me on Ko-fi. It keeps the data growing.</span>
      <span class="go">Buy me a coffee →</span>
    </a>
    <a class="card" href={LINKTREE} target="_blank" rel="noopener">
      <b>Get in touch, or collaborate</b>
      <span>My other projects, and the best ways to reach me.</span>
      <span class="go">linktr.ee/isaacLinder →</span>
    </a>
  </div>

  <p class="small muted">
    Found a wrong card, a missing deck or a misspelled name? Corrections are welcome; the data and code are open on
    <a href="https://github.com/ilind1986/pt-archive" rel="noopener">GitHub</a>.
  </p>
</article>

<style>
  article { max-width: 68ch; }
  .lede { font-size: 21px; line-height: 1.4; }
  .cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 260px), 1fr)); gap: 12px; margin: 28px 0; }
  .card {
    display: grid; gap: 6px; padding: 18px; border-radius: var(--radius); background: var(--panel); text-decoration: none;
    border: 1px solid transparent; transition: transform .15s, box-shadow .15s, border-color .15s;
  }
  .card:hover { transform: translateY(-2px); box-shadow: var(--shadow); border-color: var(--line); }
  .card span { color: var(--muted); }
  .card .go { color: var(--accent); font-weight: 600; margin-top: 4px; }
  .kofi .go { color: #4b7fd6; }
</style>
