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
  import ReferencesView from './views/ReferencesView.svelte';
  import AboutView from './views/AboutView.svelte';
  import AlmanacView from './views/AlmanacView.svelte';
  import DataView from './views/DataView.svelte';
  import AuditView from './views/AuditView.svelte';

  // Review mode exists only on the dev server; the production build drops this import entirely.
  let Feedback = $state(null);
  if (import.meta.env.DEV) import('./components/FeedbackLayer.svelte').then((m) => (Feedback = m.default));

  let ix = $state.raw(null);
  let error = $state(null);
  loadIndex().then((d) => (ix = d)).catch((e) => (error = e.message));

  const view = $derived(route.parts[0] || 'home');
  // a hover preview must not outlive the page it was opened on
  $effect(() => { route.parts; route.query; preview.img = null; preview.caption = null; });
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
    {:else if view === 'event'}<EventView {ix} id={route.parts[1]} deck={route.parts[2] === 'deck' ? +route.parts[3] : null} day2Deck={route.parts[2] === 'day2' ? +route.parts[3] : null} tab={route.parts[2] === 'pool' ? 'pool' : 'top8'} />
    {:else if view === 'player'}<PlayerView {ix} id={route.parts[1]} />
    {:else if view === 'card'}<CardView {ix} id={route.parts[1]} />
    {:else if view === 'decks'}<DecksView {ix} />
    {:else if view === 'almanac'}<AlmanacView {ix} />
    {:else if view === 'data'}<DataView />
    {:else if view === 'audit'}<AuditView />
    {:else if view === 'references'}<ReferencesView />
    {:else if view === 'about'}<AboutView />
    {:else if view === 'search'}<SearchView {ix} q={route.query.get('q') || ''} />
    {:else}<Home {ix} />{/if}
  </main>
{/if}
<Footer />
{#if Feedback}<Feedback />{/if}

{#if preview.img}
  <figure class="preview" style:left="{preview.x}px" style:top="{preview.y}px">
    <img src={preview.img} alt="" />
    {#if preview.caption}<figcaption>{preview.caption}</figcaption>{/if}
  </figure>
{/if}

<style>
  main { padding-top: 28px; padding-bottom: 64px; min-height: 60vh; }
  .preview { position: fixed; z-index: 50; width: 244px; margin: 0; pointer-events: none; }
  .preview img { display: block; width: 100%; aspect-ratio: 488 / 680; border-radius: 12px; box-shadow: var(--shadow); background: var(--panel); }
  .preview figcaption {
    margin-top: 6px; padding: 6px 10px; border-radius: 8px; background: var(--ink); color: var(--bg);
    font-size: 13px; line-height: 1.35; box-shadow: var(--shadow);
  }
</style>
