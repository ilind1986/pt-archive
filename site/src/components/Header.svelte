<script>
  import { go, href, route } from '../lib/router.svelte.js';
  import { SITE, KOFI } from '../lib/site.js';
  import { tip } from '../lib/kofi.js';
  import { scope, setScope } from '../lib/scope.svelte.js';
  let q = $state(route.query.get('q') || '');
  function submit(e) {
    e.preventDefault();
    if (q.trim()) go('search?q=' + encodeURIComponent(q.trim()));
  }
</script>

<header>
  <div class="wrap row">
    <a class="brand" href={href('')}>{SITE.first} <b>{SITE.second}</b></a>
    <nav>
      <a href={href('decks')} class:on={route.parts[0] === 'decks'}>Decks</a>
      <a href={href('almanac')} class:on={route.parts[0] === 'almanac'}>Almanac</a>
    </nav>
    <span class="seg scope" role="radiogroup" aria-label="Which decks to count">
      <button role="radio" aria-checked={!scope.day2} class:on={!scope.day2} onclick={() => setScope(false)}
        title="Count the Top 8 decks only">Top 8</button>
      <button role="radio" aria-checked={scope.day2} class:on={scope.day2} onclick={() => setScope(true)}
        title="Count every published deck from players who made Day 2 (where the lists exist)">All Day 2{#if scope.loading}…{/if}</button>
    </span>
    <form onsubmit={submit} role="search">
      <input type="search" bind:value={q} placeholder="Search a card, player, deck or event" aria-label="Search" />
    </form>
    <a class="kofi" href={KOFI} target="_blank" rel="noopener" onclick={tip} title="Support this project on Ko-fi">
      <svg viewBox="0 0 24 24" width="18" height="18" aria-hidden="true"><path fill="currentColor" d="M4 6h13v6a5 5 0 0 1-5 5H9a5 5 0 0 1-5-5V6Zm13 1h1.5a3 3 0 0 1 0 6H17v-2h1.5a1 1 0 0 0 0-2H17V7ZM3 19h15v1.5H3V19Z"/><path fill="#ff5e5b" d="M10.5 9.2c-.8-.9-2.4-.4-2.4.9 0 1.2 1.6 2.2 2.4 2.8.8-.6 2.4-1.6 2.4-2.8 0-1.3-1.6-1.8-2.4-.9Z"/></svg>
      <span>Buy me a coffee</span>
    </a>
  </div>
</header>

<style>
  header { background: var(--bg); border-bottom: 1px solid var(--line); }
  .row { display: flex; align-items: center; gap: 20px; min-height: 64px; flex-wrap: wrap; padding-block: 10px; }
  .brand { text-decoration: none; font-size: 19px; letter-spacing: -0.01em; }
  .brand b { font-weight: 700; }
  nav a { text-decoration: none; color: var(--muted); padding: 6px 2px; }
  nav a.on, nav a:hover { color: var(--ink); box-shadow: inset 0 -2px var(--accent); }
  .scope button { font-size: 13px; white-space: nowrap; }
  form { margin-left: auto; flex: 1 1 260px; max-width: 420px; }
  .kofi {
    display: inline-flex; align-items: center; gap: 8px; height: 40px; padding: 0 14px; border-radius: 99px;
    background: #72a4f2; color: #fff; text-decoration: none; font-weight: 600; font-size: 14px; white-space: nowrap;
    box-shadow: 0 1px 2px rgb(0 0 0 / .15); transition: transform .15s, box-shadow .15s;
  }
  .kofi:hover { transform: translateY(-1px); box-shadow: 0 4px 12px rgb(114 164 242 / .45); }
  @media (max-width: 600px) {
    /* phones: brand, nav and coffee button share the top row; search gets its own row below */
    .row { row-gap: 12px; }
    .kofi { order: 1; margin-left: auto; width: 40px; padding: 0; justify-content: center; }
    .kofi span { display: none; }
    form { order: 2; flex-basis: 100%; max-width: none; margin-left: 0; }
  }
  input {
    width: 100%; height: 44px; padding: 0 14px; border-radius: 99px; font-size: 16px;
    border: 1px solid var(--line); background: var(--raise);
  }
</style>
