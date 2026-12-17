#!/usr/bin/env python3
"""Collect the Constructed decklists of every player who made Day 2 of a 2019+ event, from magic.gg.

How magic.gg publishes them:
  - the event page links "<event>-<format>-decklists" articles; those link alphabetical decklist pages
    (magic.gg/decklists/<event>-standard-decklists-a-g, ...) naming every registered deck by id;
  - each deck is a JSON file on Wizards' CDN (as fetch_magicgg reads Top 8 lists);
  - "round-N-pairings" articles list who played each round. The first round with far fewer players than the one
    before is the first round after the Day 2 cut; the players paired in it (byes included) made Day 2. Events
    with no such drop (Worlds, small invitationals) had no cut: every player's list is kept.
  - the final standings table gives each player's rank and match points.

Writes data/day2/<event id>.json: {"event_id", "coverage": {...}, "decks": [...]}. Top 8 decks stay in
data/decks; the site shows both, and export_site drops a Day 2 deck that duplicates a Top 8 one.

Politeness: magic.gg allows all agents (5 s spacing, shared with fetch_magicgg); the CDN has no robots.txt and gets
1 s spacing. Everything is cached in cache/magicgg/, so re-runs and --offline make no requests.

  python3 -I scripts/fetch_day2_magicgg.py [--offline] [event_id ...]
"""
import datetime, hashlib, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import fidelity
import fetch_magicgg as M
from fetch_magicgg import get as _get, SITE, CDN, UA, CACHE, DECK_ID, clean_name, id_has_player, links
from fetch_mtgtop8 import same_player

OFFLINE = "--offline" in sys.argv
OUT = os.path.join(ROOT, "data", "day2")

# archive event id -> magic.gg event slug
EVENTS = {
    "2019-mythic-championship-iii": "mythic-championship-iii",
    "2019-mythic-championship-iv": "mythic-championship-iv",
    "2019-mythic-championship-v": "mythic-championship-v",
    "2019-mythic-championship-vi": "mythic-championship-vi",
    "2019-mythic-championship-vii": "mythic-championship-vii",
    "2020-players-tour-europe-series-1": "players-tour-brussels-2020",
    "2020-players-tour-asia-pacific-series-1": "players-tour-nagoya-2020",
    "2020-players-tour-americas-series-1": "players-tour-phoenix-2020",
    "2019-world-championship": "magic-world-championship-xxvi",
    "2020-players-tour-online-1-series-2": "players-tour-online-1",
    "2020-players-tour-online-2-series-2": "players-tour-online-2",
    "2020-players-tour-online-3-series-2": "players-tour-online-3",
    "2020-players-tour-online-4-series-2": "players-tour-online-4",
    "2020-players-tour-finals-series-2": "players-tour-finals-online-july-2020",
    "2020-mythic-invitational-2020": "mythic-invitational-august-2020",
    "2020-season-grand-finals": "2020-season-grand-finals",
    "2020-zendikar-rising-championship": "zendikar-rising-championship",
    "2021-kaldheim-championship": "kaldheim-championship",
    "2021-strixhaven-championship": "strixhaven-championship",
    "2021-world-championship": "magic-world-championship-xxvii",
    "2021-innistrad-championship": "innistrad-championship",
    "2022-neon-dynasty-championship": "neon-dynasty-championship",
    "2022-new-capenna-championship": "new-capenna-championship",
    "2022-world-championship": "magic-world-championship-xxviii",
    "2023-pt-phyrexia": "pro-tour-phyrexia",
    "2023-pt-march-of-the-machine": "pro-tour-march-of-the-machine",
    "2023-pt-the-lord-of-the-rings": "pro-tour-the-lord-of-the-rings",
    "2023-world-championship": "magic-world-championship-xxix",
    "2024-pt-murders-at-karlov-manor": "pro-tour-murders-at-karlov-manor",
    "2024-pt-outlaws-of-thunder-junction": "pro-tour-thunder-junction",
    "2024-pt-modern-horizons-3": "pro-tour-modern-horizons-3",
    "2024-world-championship": "magic-world-championship-30",
    "2025-pt-aetherdrift": "pro-tour-aetherdrift",
    "2025-pt-final-fantasy": "pro-tour-final-fantasy",
    "2025-pt-edge-of-eternities": "pro-tour-edge-of-eternities",
    "2025-world-championship": "magic-world-championship-31",
    "2026-pt-lorwyn-eclipsed": "pro-tour-lorwyn-eclipsed",
    "2026-pt-secrets-of-strixhaven": "pro-tour-secrets-of-strixhaven",
    "2026-pt-marvel-super-heroes": "pro-tour-magic-the-gathering-marvel-super-heroes",
    "2026-world-championship": "magic-world-championship-32",
}
# decklist pages an event page doesn't link (Worlds before 2023 listed every deck on pages named this way)
EXTRA = {
    "2019-world-championship": ["decklists/magic-world-championship-xxvi-standard-decklists"],
    # every Players Tour Finals list, on a page of its own (pointed out by the site's owner)
    "2020-players-tour-finals-series-2": ["events/players-tour-finals-decklists"],
    "2021-world-championship": ["decklists/magic-world-championship-xxvii-standard-decklists"],
    "2022-world-championship": ["decklists/magic-world-championship-xxviii-standard-decklists",
                                "decklists/magic-world-championship-xxviii-explorer-decklists"],
}
SKIP_ARTICLE = re.compile(r"top-8|top-4|spiciest|spiciest|metagame|mentor|draft|highlight|preview|primer")

_cdn_last = [0.0]


def retry(fn, *a):
    """A dropped connection or truncated download is retried (up to 4 tries, backing off); nothing partial is cached."""
    import http.client
    for k in range(4):
        try:
            return fn(*a)
        except (http.client.IncompleteRead, urllib.error.URLError, ConnectionError, TimeoutError) as e:
            if k == 3:
                raise
            print(f"    retrying after {type(e).__name__}", flush=True)
            time.sleep(15 * (k + 1))


def get(url):
    return retry(_get, url)


def cdn(did):
    """A deck's JSON from the CDN, cached alongside magic.gg pages; 1 s apart."""
    url = CDN + urllib.parse.quote(did) + ".json"
    path = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest())
    if os.path.exists(path):
        body = open(path, encoding="utf-8").read()
        return None if body == "\0missing" else json.loads(body)
    if OFFLINE:
        return None
    time.sleep(max(0.0, _cdn_last[0] + 1.0 - time.time()))
    _cdn_last[0] = time.time()
    try:
        body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=60).read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code not in (403, 404):
            raise
        body = "\0missing"
    open(path, "w", encoding="utf-8").write(body)
    return None if body == "\0missing" else json.loads(body)


def person(cell):
    """A player's name from a table cell: 2020 online events list Arena accounts, "Handle#1234 First_Last#56789"."""
    m = re.findall(r"([^\s#_]+(?:_[^\s#_]+)+)#\d+", cell)
    return clean_name(m[-1].replace("_", " ")) if m else clean_name(cell)


def table(page):
    rows = [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S) for r in re.findall(r"<tr[^>]*>(.*?)</tr>", page or "", re.S)]
    return [[re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", c)).strip() for c in r] for r in rows if r]


def round_players(slug, n, event_page=""):
    """Names paired in round n (both columns; 'Bye' dropped), or None if there is no such page. The event page's
    own link is used when it has one: some pairings pages carry a longer name than the event's slug."""
    linked = re.search(rf"news(?:\\u002F|/)([a-z0-9-]*-round-{n}-pairings(?:-[a-z0-9-]+)?)(?=[\"\\\\'<\s])", event_page)
    page = get(f"{SITE}news/{linked.group(1) if linked else slug + f'-round-{n}-pairings'}")
    if not page:
        return None
    rows = table(page)
    if not rows:
        return None
    # every name in each row: headers don't always line up with the cells ("Player | Opponent" over
    # "A | vs. | B"), so take any cell that isn't a table number, a score, "vs." or a bye
    names = set()
    for r in rows[1:]:
        for c in r:
            if re.search(r"[A-Za-z]", c) and not re.fullmatch(r"(?i)vs\.?|-|(awarded )?bye|table \d+|\d+-\d+(-\d+)?", c.strip()):
                names.add(person(c))
    return names


def day2_cut(slug, event_page=""):
    """(first Day 2 round, its players), (None, None) when the pairings show no cut, or (0, None) when there are
    no pairings to read."""
    prev = None
    for n in range(3, 13):
        cur = round_players(slug, n, event_page)
        if cur is None:
            return (None, None) if prev else (0, None)
        if prev and len(cur) < 0.85 * len(prev) and len(prev) - len(cur) >= 8:
            return n, cur
        prev = cur
    return None, None


def final_standings(page_slug_links):
    for url in page_slug_links:
        rows = table(get(url))
        if not rows:
            continue
        head = [h.lower() for h in rows[0]]
        rank = next((i for i, h in enumerate(head) if h in ("rank", "place", "#")), None)
        name = next((i for i, h in enumerate(head) if h in ("player", "name", "player name")), None)
        first = next((i for i, h in enumerate(head) if h == "first name"), None)
        last = next((i for i, h in enumerate(head) if h == "last name"), None)
        pts = next((i for i, h in enumerate(head) if "point" in h), None)
        if rank is None or (name is None and (first is None or last is None)):
            continue
        who = (lambda r: r[name]) if name is not None else (lambda r: f"{r[first]} {r[last]}")
        need = name if name is not None else max(first, last)
        out = []
        for r in rows[1:]:
            if len(r) > max(rank, need) and r[rank].isdigit():
                out.append({"place": int(r[rank]), "player": person(who(r)),
                            "points": int(r[pts]) if pts is not None and pts < len(r) and r[pts].isdigit() else None})
        if out:
            return url, out
    return None, []


def deck_ids(event_page, extra=()):
    """Every decklist id on the event's Constructed decklist articles and their alphabetical decklist pages (and, for
    small invitationals, on the event page itself)."""
    arts = [a for a in links(event_page, r"news(?:\\u002F|/)[a-z0-9-]*decklists[a-z0-9-]*") if not SKIP_ARTICLE.search(a)]
    pages = [SITE + a.replace("\\u002F", "/") for a in arts] + [SITE + x for x in extra]
    pages += ["https://" + p for p in links(event_page, r"magic\.gg/decklists/[a-z0-9-]+") if not SKIP_ARTICLE.search(p)]
    ids, seen, inline = (re.findall(DECK_ID, event_page) if extra else []), set(), {}
    for url in dict.fromkeys(pages):
        body = get(url) or ""
        ids += re.findall(DECK_ID, body)
        subs = [url] + ["https://" + dl for dl in links(body, r"magic\.gg/decklists/[a-z0-9-]+")
                        if not SKIP_ARTICLE.search(dl) and dl not in seen]
        for sub in subs:
            seen.add(sub.removeprefix("https://"))
            if sub != url:
                ids += re.findall(DECK_ID, get(sub) or "")
            # 2024+ articles write the decks into the page: <deck-list deck-title="Player" ...>
            for k, d in M.inline_decks([sub.removeprefix(SITE)]):
                if "draft" not in (d.get("format") or "").lower():
                    inline.setdefault((k, d.get("format")), d)
    entries = [(i, None) for i in dict.fromkeys(ids)] + [(k, d) for (k, _), d in inline.items()]
    return [u for u in dict.fromkeys(pages)], entries


def main():
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    resolve = Resolver()
    events = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "events.json")))}
    os.makedirs(OUT, exist_ok=True)
    grand = 0
    for eid, slug in EVENTS.items():
        if only and eid not in only:
            continue
        e = events.get(eid)
        page = get(SITE + "events/" + slug) if e else None
        if not page:
            print(f"{eid:44} no magic.gg event page", flush=True)
            continue
        articles, entries = deck_ids(page, EXTRA.get(eid, ()))
        ids = [k for k, _ in entries]
        if not ids:
            print(f"{eid:44} no decklist pages found", flush=True)
            continue
        cut_round, day2 = day2_cut(slug, page)
        cut_known = cut_round != 0
        st_links = [SITE + l.replace("\\u002F", "/") for l in links(page, r"news(?:\\u002F|/)[a-z0-9-]*final-standings")]
        st_url, standings = final_standings(st_links)
        if day2 is None and standings and len(ids) > 1.3 * len(standings):
            day2 = None  # odd page; keep every list
        keep = entries if day2 is None else [(i, d) for i, d in entries if any(id_has_player(i, p) for p in day2)]
        cutoff = (datetime.date.fromisoformat(e["date"]) + datetime.timedelta(days=3)).isoformat()
        decks, unresolved, missing = [], set(), 0
        for did, d in keep:
            d = d or retry(cdn, did)
            if not d:
                missing += 1
                continue
            player = clean_name(d.get("playerName") or "")
            if day2 is not None and not any(same_player(player, p) for p in day2) and not any(id_has_player(did, p) for p in day2):
                continue
            fmt = d.get("format") or ""
            if "draft" in fmt.lower() or "sealed" in fmt.lower() or fmt.lower() == "limited":
                continue
            main_, side_ = [], []
            for src, dst in ((d.get("mainDeckList") or [], main_), (d.get("sideBoard") or [], side_)):
                for c in src:
                    name = re.sub(r"<[^>]+>", "", c["name"]).strip()
                    oid = resolve(name, cutoff)
                    if oid is None:
                        unresolved.add(name)
                    dst.append([int(c["quantity"]), oid, resolve.name(oid) if oid else name])
            st = next((s for s in standings if same_player(s["player"], player)), None)
            deck = {"player": player, "place": st["place"] if st else None, "points": st["points"] if st else None,
                    "archetype": d.get("deckArchetype") or None, "format": fmt, "main": main_, "side": side_,
                    "source_url": SITE + "events/" + slug, "source": "magic.gg"}
            deck["fidelity"] = fidelity({**deck, "limited": False})
            decks.append(deck)
        decks.sort(key=lambda x: (x["place"] or 9999, x["player"]))
        cov = {"source": "magic.gg", "event_page": SITE + "events/" + slug, "articles": articles,
               "standings": st_url, "published": len(ids),
               "cut_round": cut_round or None, "cut_known": cut_known, "day2_players": len(day2) if day2 is not None else None,
               "rule": (f"players paired in round {cut_round}, the first round after the Day 2 cut" if cut_round
                        else "no round pairings published, so every published list" if cut_round == 0
                        else "no Day 2 cut in the pairings: every published list")}
        rec = {"event_id": eid, "coverage": cov, "decks": decks, "unresolved": sorted(unresolved),
               "fuzzy": dict(resolve.fuzzy)}
        resolve.fuzzy = {}
        json.dump(rec, open(os.path.join(OUT, eid + ".json"), "w"), indent=1, ensure_ascii=False)
        grand += len(decks)
        print(f"{eid:44} published={len(ids):4} cut=r{cut_round} day2={cov['day2_players']} decks={len(decks)} "
              f"missing={missing} unresolved={sorted(unresolved)[:3]}", flush=True)
    print(f"{grand} Day 2 decks from magic.gg")


if __name__ == "__main__":
    main()
