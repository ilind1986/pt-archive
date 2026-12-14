<script>
  import { go, href, route } from '../lib/router.svelte.js';
  let q = $state(route.query.get('q') || '');
  function submit(e) {
    e.preventDefault();
    if (q.trim()) go('search?q=' + encodeURIComponent(q.trim()));
  }
</script>

<header>
  <div class="wrap row">
    <a class="brand" href={href('')}>Pro Tour <b>Archive</b></a>
    <nav>
      <a href={href('decks')} class:on={route.parts[0] === 'decks'}>Decks</a>
    </nav>
    <form onsubmit={submit} role="search">
      <input type="search" bind:value={q} placeholder="Search a card, player, deck or event" aria-label="Search" />
    </form>
  </div>
</header>

<style>
  header { background: var(--bg); border-bottom: 1px solid var(--line); }
  .row { display: flex; align-items: center; gap: 20px; min-height: 64px; flex-wrap: wrap; padding-block: 10px; }
  .brand { text-decoration: none; font-size: 19px; letter-spacing: -0.01em; }
  .brand b { font-weight: 700; }
  nav a { text-decoration: none; color: var(--muted); padding: 6px 2px; }
  nav a.on, nav a:hover { color: var(--ink); box-shadow: inset 0 -2px var(--accent); }
  form { margin-left: auto; flex: 1 1 260px; max-width: 420px; }
  input {
    width: 100%; height: 44px; padding: 0 14px; border-radius: 99px; font-size: 16px;
    border: 1px solid var(--line); background: var(--raise);
  }
</style>
