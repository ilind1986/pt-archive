<script>
  import { href } from '../lib/router.svelte.js';
  import { ordinal, deckPath } from '../lib/data.js';
  import DeckRows from '../components/DeckRows.svelte';
  import { scopedDecks } from '../lib/scope.svelte.js';
  let { ix, id } = $props();
  const p = $derived(ix.playerById[id]);
  // their Top 8 decks, plus (in the Day 2 view) the Day 2 decks they played at other events
  const rows = $derived(scopedDecks(ix).filter((d) => d.pid === id).sort((a, b) => a.y - b.y || !!a.d2 - !!b.d2));
  // signature card: the non-land main-deck card in most of the player's Top 8 decks; ties go to the rarer card overall
  const sig = $derived.by(() => {
    const n = {};
    for (const d of rows) if (!d.d2) for (const c of d.c) if (!/Land/.test(ix.cards[c]?.t ?? 'Land')) n[c] = (n[c] ?? 0) + 1;
    const best = Object.keys(n).sort((a, b) => n[b] - n[a] || ix.cardDecks[a].length - ix.cardDecks[b].length)[0];
    const c = best && ix.cards[best];
    return c?.img ? { oid: best, name: c.n, art: c.img.replace('/normal/', '/art_crop/'), n: n[best] } : null;
  });
  // each finish opens the player's deck from that event when there is one (their Top 8 deck first), else the event
  const deckAt = (t) => {
    const ds = rows.filter((r) => r.e === t.event_id && !r.d2);
    return ds.find((r) => r.pl === t.place) ?? ds[0];
  };
  const finishes = $derived((p?.top8s ?? []).map((t) => ({ ...t, ev: ix.eventById[t.event_id], deck: deckAt(t) })).sort((a, b) => a.ev.date.localeCompare(b.ev.date)));
</script>

{#if !p}<p>No player with this id in the archive.</p>
{:else}
  <div class="head">
    {#if sig}
      <a class="sig" href={href('card/' + sig.oid)} title="Signature card: {sig.name} (in {sig.n} of {rows.length} of their Top 8 decks)">
        <img src={sig.art} alt="" loading="lazy" />
      </a>
    {/if}
    <div>
      <h1>{p.name}</h1>
      {#if sig}<p class="muted sigline">Signature card: <a href={href('card/' + sig.oid)}>{sig.name}</a></p>{/if}
    </div>
  </div>
  {#if p.aliases.length}<p class="muted">Also listed as {p.aliases.join(', ')}</p>{/if}
  <p class="big">{p.top8s.length} Top 8 {p.top8s.length === 1 ? 'finish' : 'finishes'}{#if p.top8s.some((t) => t.team)}{' '}({p.top8s.filter((t) => t.team).length} with a team){/if} in the archive{#if p.top8s.filter((t) => t.place === 1).length}, <b>{p.top8s.filter((t) => t.place === 1).length} {p.top8s.filter((t) => t.place === 1).length === 1 ? 'win' : 'wins'}</b>{/if}.</p>
  <div class="finishes">
    {#each finishes as f (f.event_id)}
      <a class="chip" class:on={f.place === 1} href={href(f.deck ? deckPath(f.deck) : 'event/' + f.event_id)}>{ordinal(f.place)} · {f.ev.name}{#if f.team}<span class="team"> · {f.team === true ? 'team' : f.team}</span>{/if}</a>
    {/each}
  </div>
  <h2 class="mt">Decks</h2>
  {#if rows.length}<DeckRows {ix} {rows} />{:else}<p class="muted">No decklists recovered yet.</p>{/if}
{/if}

<style>
  .head { display: flex; align-items: center; gap: 18px; margin-bottom: 8px; }
  .head h1 { margin: 0; }
  .sig { flex: none; width: 76px; height: 76px; border-radius: 50%; overflow: hidden; box-shadow: 0 0 0 3px var(--bg, #f4f3f0), 0 0 0 4px #0002; transition: transform .2s; }
  .sig:hover { transform: scale(1.06); }
  .sig img { width: 100%; height: 100%; object-fit: cover; display: block; }
  .sigline { margin: 4px 0 0; font-size: 14px; }
  .big { font-size: 20px; }
  .finishes { display: flex; flex-wrap: wrap; gap: 6px; }
  .finishes a { text-decoration: none; }
  .finishes .team { opacity: .65; }
  .mt { margin: 32px 0 8px; }
</style>
