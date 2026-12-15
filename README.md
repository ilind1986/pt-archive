# Spike Weaver

**A searchable archive of Magic: The Gathering Pro Tour history:** every Top 8 since 1996, the decks those players ran, and the cards that were legal on the day. It's named for [Spike Weaver](https://scryfall.com/search?q=%21%22Spike+Weaver%22), the only 4-mana 0/0 to take down Worlds (Brian Selden, 1998).

**Live site: https://ilind1986.github.io/pt-archive/**

## What's in it

| | |
|---|---|
| Events | 160 Pro Tours, World Championships, Mythic Championships, Players Tours and Arena championships, 1996–2027 |
| Decklists | 1,450 Top 8 decks: Constructed and Limited, playoff and Swiss, each linked to its source |
| Players | 606, with every Top 8 finish |
| Ban and restriction changes | 800, dated, across every format |

On the site you can:
- read each event's Top 8, bracket, decklists, legal sets and ban list;
- browse the **card pool**: every card legal at an event, lit up when it reached a Top 8 deck;
- look up any **card** ("has this ever made a Top 8?"), any **player**, or filter **all decks** by year, format, colour and archetype.

Each deck is marked `complete`, `maindeck-only` or `partial`, so you can see how much of the original list survives. A few early lists were never published, and the site says where.

## Run it locally

Needs Python 3.10+ (standard library only) and Node 20.19+.

```bash
./run_pipeline.sh            # download Scryfall and source pages, then rebuild all data
./run_pipeline.sh --offline  # rebuild from cached downloads
cd site && npm install && npm run dev   # http://localhost:5173
```

`npm run build` writes a static site to `site/dist` that can be hosted anywhere. A push to `main` deploys it to GitHub Pages (`.github/workflows/deploy.yml`).

## How it's organised

```
data/       the source of truth (committed): events, decklists, players, brackets, ban history,
            and hand-curated formats and corrections, each with its evidence
scripts/    the Python pipeline: fetch sources, parse, resolve card names, compute legal pools,
            check every deck's legality, export the site's data (order in run_pipeline.sh)
site/       the website (Vite + Svelte 5, static, hash-routed); its data is generated, not committed
```

A few points of design worth knowing:
- **Legality is computed for the event's date**, not today's. Each format (Standard, Extended, Block, Modern, Pioneer, Legacy, Vintage, Limited) is modelled from set release dates, rotations and the dated ban list. Every Top 8 deck is checked against its event's rules, and the build stops on errors.
- **Card names resolve to Scryfall cards that existed on the event date**, so a typo can't match a card printed later. Automatic corrections are logged in `data/review/` for a person to check.
- **Hand corrections live in `data/`**, not in code (for example `events_overrides.json` and `event_formats.json`). Each one gives its reason, and the pipeline reapplies them on every run.

## Sources and credits

- **Decklists and standings:** [MTG Wiki](https://mtg.wiki), [MTGTop8](https://mtgtop8.com), [magic.gg](https://magic.gg), and the Wizards coverage they cite.
- **Card data and images:** [Scryfall](https://scryfall.com). Images are hotlinked from Scryfall's CDN, and the site makes no API calls.

Corrections and missing lists are welcome: open an issue, or use the contact link on the site's About page.

Spike Weaver is unofficial Fan Content permitted under the Fan Content Policy. Not approved/endorsed by Wizards. Portions of the materials used are property of Wizards of the Coast. ©Wizards of the Coast LLC.
