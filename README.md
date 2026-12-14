# Spike Weaver

A searchable archive of Magic: The Gathering Pro Tour history: every Top 8, the exact decks, and the card pool legal on the day. Named for [Spike Weaver](https://scryfall.com/search?q=%21%22Spike+Weaver%22), which made the winning deck at the 1998 World Championships.

A sourced, validated dataset of *Magic: The Gathering* Pro Tour history: every event, its Top 8 decklists, and the exact card pool that was legal on the day it was played. This repository is the **data layer** (Phase 1). The website comes next.

## Status: Phase 2, site skeleton over the 1996–1999 pilot data

| | |
|---|---|
| Events in the master list (1996 to now) | 146 |
| Pilot events (1996–1999, Worlds included) | 23 |
| Top 8 slots with a decklist | 151 of 180 |
| Decklists (Worlds players have several) | 164: 144 complete, 19 partial, 1 maindeck-only |
| Top 8 brackets (QF/SF/F results) | 21 events, 147 matches |
| Players | 113 |
| Ban/restriction changes (all formats, all years) | 757 |
| Validation | 0 errors; 15/15 historical legality checks pass |

Still missing: decklists for the 1999 PT London and 1999 PT Washington D.C. Top 8s (Limited), most of 1997 PT New York, and a few others. The full list is in `build/validation.json`.

## Run it

Needs Python 3.10+ and no packages.

```
./run_pipeline.sh            # download fresh Scryfall data + mtg.wiki pages, rebuild everything
./run_pipeline.sh --offline  # reuse cached downloads
```

Downloads are cached in `cache/` and outputs go to `build/`. Neither is committed.

## Layout

```
data/                         <- committed, the source of truth
  events.json                 all PT/Worlds events (parsed from mtg.wiki)
  decks/<event_id>.json       Top 8 standings + decklists for one event
  players.json                players, aliases, Top 8 finishes
  brackets.json               Top 8 match results
  bans.json                   every B&R change: format, card, action, effective date, source
  event_formats.json          HAND-CURATED: format(s) of each event (sets, ban list to use)
  formats/standard.json       Standard set windows (parsed from mtg.wiki Standard/Timeline)
  formats/standard_overrides.json  HAND-CURATED corrections to the above, with evidence
  formats/extended.json       HAND-CURATED Extended rules and rotations
  formats/baselines.json      HAND-CURATED B&R state before the parsed timeline begins
  aliases.json                HAND-CURATED card-name typo fixes
  player_aliases.json         HAND-CURATED player-name variants
  known_issues.json           source errors we can't fix yet (shown as warnings)
  review/fuzzy_*.json         automatic typo corrections, for a human to review
scripts/                      the pipeline (see run_pipeline.sh for order)
build/                        generated: cards.json, sets.json, pools/<event>.json, validation.json,
                              stats/<event>.json (Top 8 metagame share, most-played cards, per-deck type/curve/colors)
site/                         the website (Vite + Svelte 5, static, hash-routed)
  public/data/                committed: exported by scripts/export_site.py, the only data the site loads
    pool-cards.json           every card legal at any archived event (shared by the pool files)
    pools/<event_id>.json     per format: each legal card, its first-printing set, Top 8 main/sideboard decks, copies
  src/views/                  Home, Year, Event (Top 8 + deck drawer, Card pool), Card ("ever seen?"), Player, Decks explorer, Search
.github/workflows/deploy.yml  builds site/ and publishes to GitHub Pages on push to main
```

## The site

Run the pipeline first (it ends by exporting `site/public/data`), then:

```
cd site
npm install
npm run dev        # http://localhost:5173
npm run build      # static output in site/dist, deployable anywhere
```

The **Card pool** tab of each event shows every card legal in each of its formats (basic lands left out) as a tile,
lit when it reached a Top 8 deck. Group the tiles by colour, card type, first-printing set or mana value; each group
shows how much of it was played and its share of all Top 8 main-deck cards.

Card images are hotlinked from Scryfall's CDN; the site makes no API calls at runtime.
Every URL is shareable: `#/event/1998-pt-rome/deck/0`, `#/card/<oracle id>`, `#/decks?family=control&type=standard`.

## How a deck gets in

1. `parse_events.py` reads mtg.wiki's *List of Pro Tour events*.
2. `parse_decks.py` reads each event page's **final standings** table. Those rows link to the exact deck anchor on the event's deck subpages. It then parses each `<d>` decklist block.
3. Card names are resolved to Scryfall oracle ids in `resolve.py`, in this order:
   1. hand aliases;
   2. exact match;
   3. fuzzy match among cards that **existed on the event date**.

   An exact match to a card printed *after* the event (for example "Spawning Pit" in 1999) is treated as a typo. Every fuzzy fix is logged in `data/review/`.
4. Each deck gets a **fidelity** level:
   - `complete`: 60+ main and 15 side, or 40+ for Limited, with every card identified;
   - `maindeck-only`;
   - `partial`.

   A `source_url` points to the exact section it came from.

## How legality works

`legality.py` answers "what could you play in format X on date D?":
- **Standard** uses the set windows from mtg.wiki's *Standard/Timeline*, with cited corrections.
- **Extended** uses its base sets, sets joining as they became Standard-legal, and every rotation from mtg.wiki's
  *Extended* page (1999, 2002, 2005, 2008, 2009, 2010 twice, 2011). The 1999 dual-land exception ends in Oct 2002.
- **Modern** (paper core and expansion sets since Eighth Edition, plus the Modern Horizons sets), **Pioneer** (since
  Return to Ravnica) and **Legacy/Vintage** are rules over Scryfall set types and release dates.
- **Block** uses the event's curated sets, or else the newest block at the time from Scryfall block codes, with that
  block's own ban list.
- **Limited** uses the curated sets, or else the set the event is named after ("Pro Tour March of the Machine"), or the
  newest block or core set at the time.
- **Arena-only formats** (Historic, Alchemy, Explorer, Timeless) are recorded but get no computed pool: Arena-only and
  rebalanced cards are not modelled.

Events from 2000 on get their format specs from `scripts/auto_formats.py`, which reads each event's format label (the
† marks the format the Top 8 played). Auto specs are flagged `"auto": true` in `event_formats.json`; editing an entry by
hand (removing the flag) makes it curated, and the generator leaves it alone. Validation problems in auto-specced
events are reported for review in `build/validation.json` rather than failing the build.
- **Bans and restrictions** come from replaying the *B&R timeline* up to the date. Ante cards are always banned.

`build_pools.py` then checks every Top 8 deck against its pool. It checks legal sets, banned cards, restricted cards (at most 1 copy) and the 4-copy limit. It also cross-checks the computed ban list against the one printed on the event page.

## Source disagreements found so far

- *Standard/Timeline* omits Weatherlight from the Jul 1997 window. The Worlds 1997 page and five Worlds decks show it was legal, so a correction was added.
- Event pages for 1999 Worlds Extended, 1999 PT Chicago and 1999 PT New York list ban lists that differ from the dated B&R timeline. These are kept as warnings, and the timeline is used.
- One Mirage sealed deck (1996 PT Atlanta, John Yoo) lists *Desert Nomads*, an Arabian Nights card. It is recorded in `known_issues.json`.

## Sources and credits

Event, deck and B&R data: [MTG Wiki](https://mtg.wiki), with the original coverage it cites. Check MTG Wiki's content license before republishing its text. Card data and images: [Scryfall](https://scryfall.com). *Magic: The Gathering* is © Wizards of the Coast. This is unofficial Fan Content, permitted under the Wizards of the Coast Fan Content Policy. It is not approved or endorsed by Wizards.

## Review mode (local only)

Running the dev server (`npm run dev` in `site/`) adds a **Review** button in the bottom-left corner. Turn it on,
click any element, type a note and press Enter. Notes are saved to `feedback/notes.json` (git-ignored) with the page,
the element and its text. `python3 -I scripts/feedback.py` lists open notes, and `feedback.py done <id> "<reply>"` marks
one done, with the reply shown in the page's notes panel. None of this is in the production build.
