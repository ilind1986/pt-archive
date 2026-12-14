<script>
  import { href } from '../lib/router.svelte.js';
  const groups = [
    {
      title: 'Where the data comes from',
      items: [
        ['MTG Wiki', 'https://mtg.wiki', 'Event pages, Top 8 standings and brackets, “Top 8 decks” pages, the Standard timeline and the banned and restricted timeline. Every deck in this archive links to the page it came from.'],
        ['Scryfall', 'https://scryfall.com', 'Card data and every card image (bulk data, hotlinked from Scryfall’s image CDN).'],
        ['Wizards of the Coast event coverage', 'https://magic.wizards.com/en/news', 'The original coverage most of the wiki’s decklists cite; older pages survive through the Internet Archive.'],
        ['magic.gg', 'https://magic.gg', 'Official coverage and decklists for modern-era Pro Tours.'],
        ['Wikipedia: List of Pro Tour events', 'https://en.wikipedia.org/wiki/List_of_Magic:_The_Gathering_Pro_Tour_events', 'Cross-check for event dates, locations and winners.'],
        ['MTG Elo Project', 'https://www.mtgeloproject.net', 'Match-level results and player histories.'],
        ['MTGGoldfish tournament pages', 'https://www.mtggoldfish.com', 'The model for the metagame share and most-played cards breakdowns here.'],
        ['Internet Archive', 'https://web.archive.org', 'Without it, much of the first decade of coverage would be gone.'],
      ],
    },
    {
      title: 'In tribute',
      items: [
        ['The Dojo', 'https://mtg.wiki/page/The_Dojo', 'Frank Kusumoto’s Magic Dojo (1995–2001), one of the first Magic websites. Its tournament reports and “Decks to Beat” shaped how a generation thought about the game. A fan archive survives at classicdojo.org.', 'http://www.classicdojo.org'],
        ['Library of Leng', 'https://library-of-leng.com', 'Gregor Stocks’ search engine giving stable links to some 150,000 strategy articles from across the game’s history, including from sites that have gone dark.'],
        ['Next Level Magic, Patrick Chapin', 'https://nextlevelmagic.com/', 'Chapin’s strategy book, now Next Level Magic Forever: “the complete strategy guide to Magic: The Gathering, from your first deck to world-class play.” The 2015 paperback edition is at Star City Games.', 'https://starcitygames.com/next-level-magic-paperback-2015-edition/?sku=SUP-SCG-BKS-NEXTLEVELMAGIC-PAPERBACK'],
        ['Eternal Central, Stephen Menendian and Jason Jaco', 'https://www.eternalcentral.com/product-category/physical-books/', 'The home of Vintage theory and history, publisher of Understanding Gush and Eldrazi Meditations, and of Menendian’s Schools of Magic: History of Vintage.'],
        ['Brian David-Marshall', 'https://mtg.wiki/page/Brian_David-Marshall', 'Judge at the first Pro Tour, longtime coverage voice and the Pro Tour Historian (now Emeritus), who presided over the Hall of Fame inductions. His Oral History of the First Pro Tour is the best place to start.', 'https://magic.wizards.com/en/news/feature/oral-history-first-pro-tour-2016-12-22'],
      ],
    },
  ];
</script>

<h1>References</h1>
<p class="lede">
  This archive is a reading of other people’s work. Decklists were typed up from coverage written on deadline in
  hotel ballrooms, kept alive by wiki editors and archivists. Here is where everything came from, and the places that
  taught the game to the people in these Top 8s.
</p>

{#each groups as g (g.title)}
  <section>
    <h2>{g.title}</h2>
    <ul>
      {#each g.items as [name, url, text, extra] (name)}
        <li>
          <a class="name" href={url} rel="noopener" target="_blank">{name} ↗</a>
          <p>{text}</p>
          {#if extra}<a class="small extra" href={extra} rel="noopener" target="_blank">{new URL(extra).hostname.replace('www.', '')} ↗</a>{/if}
        </li>
      {/each}
    </ul>
  </section>
{/each}

<section>
  <h2>How to read this archive</h2>
  <p class="small muted">
    Every deck carries a fidelity mark: <b>complete</b> (60+ main and full sideboard), <b>partial</b>, or
    <b>maindeck-only</b>. Legal card pools are computed from set release dates, the Standard and Extended rotation rules,
    and the dated banned and restricted timeline. Where sources disagree, the disagreement is noted rather than silently
    resolved. Corrections are welcome. <a href={href('')}>Back to the archive</a>.
  </p>
</section>

<style>
  h1 { margin-bottom: 10px; }
  .lede { font-size: 18px; color: var(--muted); max-width: 62ch; }
  section { margin-top: 36px; }
  ul { list-style: none; padding: 0; margin: 12px 0 0; display: grid; grid-template-columns: repeat(auto-fill, minmax(min(100%, 340px), 1fr)); gap: 12px; }
  li { background: var(--panel); border-radius: var(--radius); padding: 16px 18px; }
  .name { font-weight: 600; text-decoration: none; }
  .name:hover { color: var(--accent); }
  p { margin: 6px 0; max-width: 65ch; }
  .extra { color: var(--muted); text-decoration: none; }
</style>
