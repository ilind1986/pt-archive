<script>
  // Local review mode (dev server only): click any element, leave a note. Notes go to feedback/notes.json
  // through the dev server, where Claude reads them, makes the change and marks them done.
  import { tick } from 'svelte';

  let on = $state(false);
  let panel = $state(false);
  let notes = $state([]);
  let hover = $state(null); // rect of the element under the pointer
  let draft = $state(null); // { rect, selector, label, snippet, x, y }
  let text = $state('');
  let saving = $state(false);
  let hash = $state(location.hash);
  let pins = $state([]); // [{ n, x, y }]
  let box;

  const here = $derived(notes.filter((n) => n.route === hash));
  const open = $derived(notes.filter((n) => n.status === 'open'));

  async function refresh() {
    try { notes = await (await fetch('/__feedback')).json(); } catch { /* server restarting */ }
  }
  refresh();

  const ours = (el) => el?.closest?.('[data-fb]');

  // A selector that finds the same element again: nearest id, then tag:nth-of-type steps.
  function selectorFor(el) {
    const steps = [];
    for (let e = el; e && e !== document.body; e = e.parentElement) {
      if (e.id) { steps.unshift('#' + CSS.escape(e.id)); break; }
      let i = 1;
      for (let s = e.previousElementSibling; s; s = s.previousElementSibling) if (s.tagName === e.tagName) i++;
      steps.unshift(`${e.tagName.toLowerCase()}:nth-of-type(${i})`);
    }
    return steps.join(' > ');
  }
  // Human description: the element, plus the heading of the section it sits in.
  function labelFor(el) {
    const what = el.getAttribute('aria-label') || el.getAttribute('alt') || el.textContent.trim().replace(/\s+/g, ' ').slice(0, 60);
    let head = '';
    for (let e = el; e && !head; e = e.parentElement) {
      const h = e.matches?.('h1,h2,h3') ? e : e.querySelector?.(':scope > h1, :scope > h2, :scope > h3, :scope > div > h2');
      if (h && h !== el) head = h.textContent.trim().slice(0, 60);
    }
    return `<${el.tagName.toLowerCase()}> ${what ? `“${what}”` : ''}${head ? ` in “${head}”` : ''}`.trim();
  }

  function move(e) {
    if (draft || ours(e.target)) { if (!draft) hover = null; return; }
    hover = e.target.getBoundingClientRect();
  }
  async function pick(e) {
    if (ours(e.target)) return;
    e.preventDefault(); e.stopPropagation();
    if (draft) return;
    const el = e.target;
    draft = {
      rect: el.getBoundingClientRect(), selector: selectorFor(el), label: labelFor(el),
      snippet: el.textContent.trim().replace(/\s+/g, ' ').slice(0, 200),
      x: Math.min(e.clientX, innerWidth - 340), y: Math.min(e.clientY + 12, innerHeight - 190),
    };
    text = '';
    await tick();
    box?.focus();
  }
  function block(e) { if (!ours(e.target)) { e.preventDefault(); e.stopPropagation(); } }
  function key(e) {
    if (e.key !== 'Escape') return;
    if (draft) draft = null; else on = false;
  }

  async function submit() {
    if (!text.trim() || saving) return;
    saving = true;
    const res = await fetch('/__feedback', {
      method: 'POST', headers: { 'content-type': 'application/json' },
      body: JSON.stringify({ route: location.hash, selector: draft.selector, label: draft.label, snippet: draft.snippet, text, viewport: `${innerWidth}x${innerHeight}` }),
    });
    saving = false;
    if (res.ok) { draft = null; text = ''; await refresh(); placePins(); }
  }
  async function remove(id) {
    await fetch('/__feedback/delete', { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ id }) });
    await refresh(); placePins();
  }

  function placePins() {
    pins = here.filter((n) => n.status === 'open').flatMap((n) => {
      const el = document.querySelector(n.selector);
      if (!el) return [];
      const r = el.getBoundingClientRect();
      return r.width || r.height ? [{ n, x: Math.max(4, r.right - 12), y: Math.max(4, r.top - 10) }] : [];
    });
  }

  // While on: capture clicks before the page sees them, keep pins in place.
  $effect(() => {
    if (!on) { hover = null; draft = null; pins = []; return; }
    const opts = { capture: true };
    const onHash = () => { hash = location.hash; draft = null; setTimeout(placePins, 400); };
    addEventListener('mousemove', move, opts);
    addEventListener('click', pick, opts);
    addEventListener('mousedown', block, opts);
    addEventListener('submit', block, opts);
    addEventListener('keydown', key, opts);
    addEventListener('scroll', placePins, opts);
    addEventListener('resize', placePins);
    addEventListener('hashchange', onHash);
    const t = setInterval(placePins, 800);
    refresh().then(placePins);
    return () => {
      removeEventListener('mousemove', move, opts); removeEventListener('click', pick, opts);
      removeEventListener('mousedown', block, opts); removeEventListener('submit', block, opts);
      removeEventListener('keydown', key, opts); removeEventListener('scroll', placePins, opts);
      removeEventListener('resize', placePins); removeEventListener('hashchange', onHash); clearInterval(t);
    };
  });
  $effect(() => { const h = () => (hash = location.hash); addEventListener('hashchange', h); return () => removeEventListener('hashchange', h); });
  // Claude updates notes.json from outside the page (marks notes done, adds replies): keep re-reading it.
  $effect(() => {
    if (!on && !panel) return;
    refresh();
    const t = setInterval(refresh, 3000);
    addEventListener('focus', refresh);
    return () => { clearInterval(t); removeEventListener('focus', refresh); };
  });

  function enter(e) { if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); submit(); } }
  const ago = (iso) => new Date(iso).toLocaleString(undefined, { month: 'short', day: 'numeric', hour: 'numeric', minute: '2-digit' });
</script>

<div data-fb>
  {#if on && hover && !draft}
    <div class="hl" style:left="{hover.left}px" style:top="{hover.top}px" style:width="{hover.width}px" style:height="{hover.height}px"></div>
  {/if}
  {#if draft}
    <div class="hl fixed" style:left="{draft.rect.left}px" style:top="{draft.rect.top}px" style:width="{draft.rect.width}px" style:height="{draft.rect.height}px"></div>
    <form class="pop" style:left="{draft.x}px" style:top="{draft.y}px" onsubmit={(e) => { e.preventDefault(); submit(); }}>
      <p class="lbl">{draft.label}</p>
      <textarea bind:this={box} bind:value={text} onkeydown={enter} rows="3" placeholder="What should change?"></textarea>
      <div class="row">
        <span class="hint">Enter to save · Shift+Enter new line · Esc cancel</span>
        <button type="button" class="ghost" onclick={() => (draft = null)}>Cancel</button>
        <button type="submit" disabled={!text.trim() || saving}>Save</button>
      </div>
    </form>
  {/if}
  {#each pins as p (p.n.id)}
    <button class="pin" style:left="{p.x}px" style:top="{p.y}px" title={p.n.text} onclick={() => (panel = true)}>{p.n.id}</button>
  {/each}

  {#if panel}
    <aside class="panel">
      <header>
        <b>Notes on this page</b>
        <span class="muted">{open.length} open in total</span>
        <button class="x" onclick={() => (panel = false)} aria-label="Close notes">×</button>
      </header>
      {#each here.toReversed() as n (n.id)}
        <div class="note" class:done={n.status !== 'open'}>
          <div class="meta"><span class="id">#{n.id}</span> {n.label} <span class="muted">· {ago(n.created)}</span></div>
          <p>{n.text}</p>
          {#if n.status !== 'open'}<p class="reply"><b>{n.status}</b>{n.reply ? ` · ${n.reply}` : ''}</p>
          {:else}<button class="ghost small" onclick={() => remove(n.id)}>Delete</button>{/if}
        </div>
      {:else}
        <p class="muted">No notes here yet. Turn on review mode and click anything.</p>
      {/each}
    </aside>
  {/if}

  <div class="dock">
    <button class="toggle" class:on onclick={() => { on = !on; if (!on) draft = null; }} aria-pressed={on}>
      {on ? 'Reviewing: click anything' : 'Review'}
    </button>
    <button class="count" onclick={() => (panel = !panel)} aria-label="Show notes">{here.filter((n) => n.status === 'open').length}<span>/{open.length}</span></button>
  </div>
</div>

<style>
  [data-fb] { --fb: #2b6cff; font: 14px/1.4 Inter, system-ui, sans-serif; }
  .hl { position: fixed; z-index: 9998; pointer-events: none; outline: 2px solid var(--fb); outline-offset: 2px; border-radius: 4px; background: rgb(43 108 255 / .08); transition: all .06s; }
  .pop {
    position: fixed; z-index: 10001; width: 330px; background: #fff; color: #111; border-radius: 12px; padding: 12px;
    box-shadow: 0 12px 40px rgb(0 0 0 / .25), 0 0 0 1px rgb(0 0 0 / .08);
  }
  .lbl { margin: 0 0 8px; font-size: 12px; color: #555; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
  textarea { width: 100%; box-sizing: border-box; font: inherit; font-size: 15px; border: 1px solid #ccd; border-radius: 8px; padding: 8px; resize: vertical; }
  textarea:focus { outline: 2px solid var(--fb); border-color: transparent; }
  .row { display: flex; gap: 8px; align-items: center; margin-top: 8px; }
  .hint { flex: 1; font-size: 11px; color: #777; }
  button { font: inherit; cursor: pointer; border: 0; border-radius: 99px; padding: 6px 14px; background: var(--fb); color: #fff; font-weight: 600; }
  button:disabled { opacity: .4; cursor: default; }
  button.ghost { background: transparent; color: #333; box-shadow: inset 0 0 0 1px #ccd; }
  button.small { padding: 3px 10px; font-size: 12px; }
  .pin {
    position: fixed; z-index: 9999; min-width: 22px; height: 22px; padding: 0 6px; font-size: 11px; line-height: 22px;
    box-shadow: 0 2px 6px rgb(0 0 0 / .3);
  }
  .dock { position: fixed; z-index: 10000; left: 16px; bottom: 16px; display: flex; gap: 6px; }
  .toggle { background: #111; box-shadow: 0 4px 14px rgb(0 0 0 / .25); }
  .toggle.on { background: var(--fb); }
  .count { background: #fff; color: #111; box-shadow: 0 4px 14px rgb(0 0 0 / .2); }
  .count span { color: #888; font-weight: 400; }
  .panel {
    position: fixed; z-index: 10000; left: 16px; bottom: 64px; width: 360px; max-height: 60vh; overflow: auto;
    background: #fff; color: #111; border-radius: 12px; padding: 12px 14px; box-shadow: 0 12px 40px rgb(0 0 0 / .25);
  }
  .panel header { display: flex; gap: 8px; align-items: baseline; margin-bottom: 6px; }
  .panel header b { flex: 1; }
  .x { background: none; color: #333; padding: 0 4px; font-size: 20px; line-height: 1; }
  .muted { color: #888; font-size: 12px; }
  .note { border-top: 1px solid #eee; padding: 8px 0; }
  .note p { margin: 4px 0; }
  .note.done { opacity: .6; }
  .meta { font-size: 12px; color: #555; }
  .id { font-weight: 700; color: var(--fb); }
  .reply { font-size: 13px; color: #1a7f37; }
</style>
