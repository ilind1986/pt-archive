<script>
  import { loadIndex } from './lib/data.js';
  import { route } from './lib/router.svelte.js';
  import { preview } from './lib/preview.svelte.js';
  import Header from './components/Header.svelte';
  import Timeline from './components/Timeline.svelte';
  import Footer from './components/Footer.svelte';
  import Home from './views/Home.svelte';
  import YearView from './views/YearView.svelte';
  import EventView from './views/EventView.svelte';
  import PlayerView from './views/PlayerView.svelte';
  import CardView from './views/CardView.svelte';
  import DecksView from './views/DecksView.svelte';
  import SearchView from './views/SearchView.svelte';

  let ix = $state.raw(null);
  let error = $state(null);
  loadIndex().then((d) => (ix = d)).catch((e) => (error = e.message));

  const view = $derived(route.parts[0] || 'home');
  const year = $derived(
    view === 'year' ? +route.parts[1] :
    view === 'event' && ix ? ix.eventById[route.parts[1]]?.year : null
  );
</script>

<Header />
{#if error}
  <main class="wrap"><p>Couldn't load the archive data ({error}).</p></main>
{:else if !ix}
  <main class="wrap"><p class="muted">Loading the archive…</p></main>
{:else}
  <Timeline {ix} selected={year} />
  <main class="wrap">
    {#if view === 'year'}<YearView {ix} year={+route.parts[1]} />
    {:else if view === 'event'}<EventView {ix} id={route.parts[1]} deck={route.parts[2] === 'deck' ? +route.parts[3] : null} />
    {:else if view === 'player'}<PlayerView {ix} id={route.parts[1]} />
    {:else if view === 'card'}<CardView {ix} id={route.parts[1]} />
    {:else if view === 'decks'}<DecksView {ix} />
    {:else if view === 'search'}<SearchView {ix} q={route.query.get('q') || ''} />
    {:else}<Home {ix} />{/if}
  </main>
{/if}
<Footer />

{#if preview.img}
  <img class="preview" src={preview.img} alt="" style:left="{preview.x}px" style:top="{preview.y}px" />
{/if}

<style>
  main { padding-top: 28px; padding-bottom: 64px; min-height: 60vh; }
  .preview {
    position: fixed; z-index: 50; width: 244px; aspect-ratio: 488 / 680; border-radius: 12px;
    box-shadow: var(--shadow); pointer-events: none; background: var(--panel);
  }
</style>
