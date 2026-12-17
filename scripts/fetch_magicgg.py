#!/usr/bin/env python3
"""Fill Top 8 decklists (and, where missing, Top 8 standings) for 2019+ events from magic.gg.

How magic.gg publishes them:
  - each event page (magic.gg/events/<slug>) names its Top 8 decklists by id ("===decklistId:_<id>===") and links
    its final standings article;
  - each decklist is a JSON file on Wizards' CDN (the page loads it the same way): player, archetype, format,
    main deck and sideboard;
  - the final standings article is a plain HTML table, ranks 1-8 being the Top 8 after the playoffs.

Never replaces a deck that is already there. Every deck links to its magic.gg event page.

Politeness: magic.gg's robots.txt allows all agents; the CDN has none. Requests are spaced 5 s apart, sent with a
generic user agent, and cached in cache/magicgg/ so re-runs (and --offline) make no requests.

  python3 -I scripts/fetch_magicgg.py [--offline]
"""
import datetime, hashlib, html, json, os, re, sys, time, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import fidelity
from fetch_mtgtop8 import same_player
from parse_decks import fold, parse_standings

SITE = "https://magic.gg/"
CDN = "https://d3ke0m2z3n6in9.cloudfront.net/"
UA = "SpikeWeaver/0.1 (fan-made Pro Tour history archive)"
CACHE = os.path.join(ROOT, "cache", "magicgg")
DELAY = 5.0
OFFLINE = "--offline" in sys.argv

# archive event id -> magic.gg pages: an event slug (magic.gg/events/<slug>) or a news/... article path
SLUGS = {
    # World Championships: the event page, then the Top 8 / standings articles mtg.wiki cites
    "2019-world-championship": ["magic-world-championship-xxvi", "news/magic-world-championship-xxvi-decklists"],
    "2021-world-championship": ["magic-world-championship-xxvii", "news/magic-world-championship-xxvii-metagame-breakdown", "decklists/magic-world-championship-xxvii-draft-decklists"],
    "2022-world-championship": ["magic-world-championship-xxviii", "news/magic-world-championship-xxviii-final-standings", "decklists/magic-world-championship-xxviii-draft-decklists"],
    "2023-world-championship": ["magic-world-championship-xxix", "news/magic-world-championship-xxix-top-8-players-and-decklists"],
    "2024-world-championship": ["magic-world-championship-30", "news/magic-world-championship-30-top-8-highlights"],
    "2025-world-championship": ["magic-world-championship-31", "news/magic-world-championship-31-top-8-players-and-decks"],
    "2026-world-championship": ["magic-world-championship-32", "news/magic-world-championship-32-top-8-players-and-decks"],
    "2019-mythic-championship-ii": ["mythic-championship-ii"],
    "2019-mythic-championship-iii": ["mythic-championship-iii"],
    "2019-mythic-championship-vii": ["mythic-championship-vii"],
    "2020-players-tour-europe-series-1": ["players-tour-brussels-2020"],
    "2020-players-tour-asia-pacific-series-1": ["players-tour-nagoya-2020"],
    "2020-players-tour-americas-series-1": ["players-tour-phoenix-2020"],
    "2020-players-tour-online-1-series-2": ["players-tour-online-1", "players-tour-online-series-2-event-1"],
    "2020-players-tour-online-2-series-2": ["players-tour-online-2", "news/players-tour-online-2-top-8-decklists"],
    "2020-players-tour-online-3-series-2": ["players-tour-online-3", "players-tour-online-series-2-event-3"],
    "2020-players-tour-online-4-series-2": ["players-tour-online-4", "players-tour-online-series-2-event-4"],
    "2020-players-tour-finals-series-2": ["players-tour-finals-online-july-2020", "news/players-tour-finals-top-8-decklists-july-2020"],
    "2020-mythic-invitational-2020": ["news/2020-mythic-invitational-top-8-decklists-and-player-profiles"],
    "2020-zendikar-rising-championship": ["zendikar-rising-championship"],
    "2021-kaldheim-championship": ["kaldheim-championship"],
    "2021-strixhaven-championship": ["strixhaven-championship"],
    "2021-innistrad-championship": ["innistrad-championship"],
    "2022-neon-dynasty-championship": ["neon-dynasty-championship"],
    "2022-new-capenna-championship": ["streets-of-new-capenna-championship", "new-capenna-championship"],
    # later Pro Tours: MTGTop8 has most of their Top 8; these fill the lists it lacks
    "2024-pt-outlaws-of-thunder-junction": ["pro-tour-thunder-junction"],
    "2026-pt-lorwyn-eclipsed": ["pro-tour-lorwyn-eclipsed", "news/top-8-players-and-decks-of-pro-tour-lorwyn-eclipsed"],
    # draft Top 8s: the playoff draft decks, published on their own decklist page
    "2026-pt-marvel-super-heroes": ["decklists/pro-tour-marvel-super-heroes-top-8-draft-decks"],
}

_last = [0.0]


def get(url):
    """Body of url, or None for a missing page. Cached; network requests spaced DELAY seconds apart."""
    path = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest())
    if os.path.exists(path):
        body = open(path, encoding="utf-8").read()
        return None if body == "\0missing" else body
    if OFFLINE:
        return None
    time.sleep(max(0.0, _last[0] + DELAY - time.time()))
    _last[0] = time.time()
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    try:
        body = urllib.request.urlopen(req, timeout=60).read().decode("utf-8")
    except urllib.error.HTTPError as e:
        if e.code not in (403, 404):
            raise
        body = "\0missing"
    os.makedirs(CACHE, exist_ok=True)
    open(path, "w", encoding="utf-8").write(body)
    return None if body == "\0missing" else body


def unjs(s):
    return s.encode().decode("unicode_escape") if "\\u" in s else s


DECK_ID = r"decklistId:([^\"=\\]*?[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})"


def links(page, pattern):
    return sorted(set(m.replace("\\u002F", "/") for m in re.findall(pattern, page)))


def event_page(slugs):
    """(first page found, decklist ids, final standings url) over every listed page. Newer events name their Top 8
    lists on the event page; older ones in news articles, or in magic.gg decklist pages those articles link to."""
    first, ids, standings = None, [], None
    for slug in slugs:
        path = slug if "/" in slug else "events/" + slug
        page = get(SITE + path)
        if not page:
            continue
        first = first or path
        if not standings:
            m = re.search(r'finalStandingsLink:"([^"]+)"', page)
            standings = unjs(m.group(1)) if m else None
        if not standings:
            found = links(page, r"news(?:\\u002F|/)[a-z0-9-]*final-standings")
            standings = SITE + found[0] if found else None
        here = re.findall(DECK_ID, page)
        if not here:
            for art in links(page, r"news(?:\\u002F|/)[a-z0-9-]*decklists[a-z0-9-]*"):
                body = get(SITE + art) or ""
                here += re.findall(DECK_ID, body)
                for dl in links(body, r"magic\.gg/decklists/[a-z0-9-]+"):
                    here += re.findall(DECK_ID, get("https://" + dl) or "")
        ids += here
    return first, list(dict.fromkeys(ids)), standings


def inline_decks(slugs):
    """Decklists written into the page itself (2025+ articles): <deck-list deck-title="Player" subtitle="Archetype"
    format="Standard"><main-deck>4 Card ...</main-deck><side-board>...</side-board></deck-list>. Returned in the
    CDN decklist shape, keyed by a pseudo id holding the player's name."""
    out = []
    for slug in slugs:
        page = get(SITE + (slug if "/" in slug else "events/" + slug)) or ""
        for attrs, body in re.findall(r"<deck-list([^>]*)>(.*?)</deck-list>", page, re.S):
            a = dict(re.findall(r'([\w-]+)="([^"]*)"', attrs))
            # one card per line, either bare ("4 Card") or wrapped in <p> tags ("<p>4 Card</p>")
            # card names can carry a trailing link id: "Dauthi Voidwalker [2omOZighidRHh7NA0kXzxW]"
            part = lambda tag: [{"quantity": int(q), "name": re.sub(r"\s*\[[A-Za-z0-9]{12,}\]$", "", html.unescape(n.strip()))} for q, n in
                                re.findall(r"^\s*(\d+)\s+(.+?)\s*$", re.sub(r"</?p>", "\n", (re.search(rf"<{tag}>(.*?)</{tag}>", body, re.S) or [None, ""])[1]), re.M)]
            player = html.unescape(a.get("deck-title", ""))
            out.append(("_" + player + "_inline", {"playerName": player, "deckArchetype": html.unescape(a.get("subtitle", "")) or None,
                                                   "format": a.get("format", ""), "event": a.get("event-name"),
                                                   "mainDeckList": part("main-deck"), "sideBoard": part("side-board")}))
    return out


def wiki_standings(e):
    """Top 8 from the event's cached mtg.wiki page, for events magic.gg has no standings table for."""
    path = os.path.join(ROOT, "cache", "wiki", re.sub(r"[^\w.-]+", "_", e.get("wiki") or "") + ".txt")
    if not os.path.exists(path):
        return []
    rows = parse_standings(open(path, encoding="utf-8").read(), (e.get("wiki") or "").partition("#")[2] or None, e.get("winner"))
    return [{"place": r["place"], "player": r["player"], "archetype": r.get("archetype"), "refs": [e.get("source_url")]}
            for r in rows if r["place"] <= 8]


def clean_name(n):
    n = re.sub(r"\s*\[[^\]]*\]\s*", " ", html.unescape(re.sub(r"<[^>]+>", "", n))).replace("*", "").strip()
    n = re.sub(r"(?<=\w)=(?=\w)", "-", n).strip("= ")  # source typos: "=Eric Froehlich", "Tzu=Ching Kuo"
    if "," in n:  # "Barclay, Brad"
        last, first = [x.strip() for x in n.split(",", 1)]
        n = f"{first} {last}"
    return re.sub(r"\s+", " ", n)


def top8_standings(url):
    """Ranks 1-8 of the final standings table, reading its header to find the rank and name columns."""
    page = get(url) if url else None
    if not page:
        return []
    rows = [re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S) for r in re.findall(r"<tr[^>]*>(.*?)</tr>", page, re.S)]
    rows = [[re.sub(r"<[^>]+>", "", c).strip() for c in r] for r in rows if r]
    if not rows:
        return []
    head = [h.lower() for h in rows[0]]
    col = lambda *names: next((i for i, h in enumerate(head) if any(n == h or n in h.split() for n in names)), None)
    rank = col("rank", "place", "#")
    first, last, name = col("first"), col("last"), col("name", "player")
    if rank is None:
        return []
    out = []
    for r in rows[1:]:
        if len(r) <= rank or not r[rank].strip().isdigit():
            continue
        if first is not None and last is not None and max(first, last) < len(r):
            n = f"{r[first]} {r[last]}"
        elif name is not None and name < len(r):
            n = r[name]
        else:
            continue
        n, place = clean_name(n), int(r[rank])
        if 1 <= place <= 8 and n:
            out.append({"place": place, "player": n, "archetype": None, "refs": [url]})
    return sorted(out, key=lambda s: s["place"])[:8]


def id_has_player(did, player):
    """Decklist ids carry the player's name: "_First Last_Event_..." (2021+) or "Arch_Type_First_Last_Event_..." (2019-20)."""
    if did.startswith("_"):  # "_Salvatto, Luis_2020 Mythic Invitational_..." -> "_Luis Salvatto_..."
        name = clean_name(did.split("_")[1])
        if same_player(player, name):
            return True
        did = "_" + name + "_" + "_".join(did.split("_")[2:])
    # fold accents, and treat German oe/ae/ue spellings as the umlaut they stand for (Goertzen = Görtzen)
    flat = lambda x: re.sub(r"(?<=[aou])e", "", re.sub(r"[^a-z0-9]+", " ", fold(x.replace("ł", "l").replace("Ł", "L")).lower())).strip()
    p, d = flat(player), flat(did)
    if f" {p} " in f" {d} ":
        return True
    # "Thomas White" in the standings, "Tom_White" in the id: same surname, same first initial just before it
    pt, dt = p.split(), d.split()
    return len(pt) >= 2 and any(dt[i] == pt[-1] and dt[i - 1][:1] == pt[0][:1] for i in range(1, len(dt)))


def surname(n):
    return re.sub(r"[^a-z]", "", fold(clean_name(n)).lower().split()[-1]) if n.strip() else ""


def find_standing(standings, did, name):
    """The Top 8 entry for a decklist; else the only Top 8 player with its surname (names can differ between the wiki
    and a player's own registration, e.g. a changed first name), flagged so the registered name can be used."""
    for st in standings:
        if same_player(st["player"], clean_name(name)) or id_has_player(did, st["player"]):
            return st, False
    same = [st for st in standings if surname(st["player"]) and surname(st["player"]) == surname(name)]
    return (same[0], True) if len(same) == 1 else (None, False)


def main():
    resolve = Resolver()
    events = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "events.json")))}
    total = 0
    for eid, slugs in SLUGS.items():
        e = events.get(eid)
        p = os.path.join(ROOT, "data", "decks", eid + ".json")
        if not e or not os.path.exists(p):
            print(f"{eid:42} skipped: no event or deck file")
            continue
        rec = json.load(open(p))
        # re-runs replace this script's own earlier output
        rec["decks"] = [d for d in rec["decks"] if d.get("source") != "magic.gg"]
        if any("magic.gg" in (r or "") for s_ in rec["standings"] for r in s_.get("refs") or []) or \
                any(not s_["player"].strip() for s_ in rec["standings"]):
            rec["standings"] = []
        slug, ids, standings_url = event_page(slugs)
        if not slug:
            json.dump(rec, open(p, "w"), indent=1, ensure_ascii=False)  # keep the reset of earlier output
            print(f"{eid:42} no magic.gg event page (tried {', '.join(slugs)})")
            continue
        page_url = SITE + slug
        if not rec["standings"]:
            rec["standings"] = top8_standings(standings_url) or wiki_standings(e)
        have = {(d["placing"], (d.get("format") or "").lower()) for d in rec["decks"]}
        placed = {d["placing"] for d in rec["decks"]}
        # only the Top 8 players' lists: the id carries the player's name
        ids = [i for i in ids if any(id_has_player(i, s_["player"]) for s_ in rec["standings"])
               or find_standing(rec["standings"], i, re.sub(r"^[A-Za-z]+_[A-Za-z]+_", "", i).split("_Players")[0].replace("_", " "))[0]]
        cutoff = (datetime.date.fromisoformat(e["date"]) + datetime.timedelta(days=3)).isoformat()
        added, unresolved, unmatched = 0, set(), []
        entries = [(did, None) for did in ids] + [x for x in inline_decks(slugs)
                                                  if any(id_has_player(x[0], s_["player"]) for s_ in rec["standings"])]
        for did, d in entries:
            if d is None:
                raw = get(CDN + urllib.parse.quote(did) + ".json")
                if not raw:
                    continue
                d = json.loads(raw)
            st, by_surname = find_standing(rec["standings"], did, d["playerName"])
            if st and by_surname:  # use the name the player registered under
                print(f"    {eid}: {st['player']!r} -> {clean_name(d['playerName'])!r} (registered name)")
                st["player"] = clean_name(d["playerName"])
            if not st:
                unmatched.append(d["playerName"])
                continue
            fmt = d.get("format") or ""
            if (st["place"], fmt.lower()) in have or (st["place"] in placed and not fmt):
                continue
            main_, side_ = [], []
            for src, dst in ((d.get("mainDeckList") or [], main_), (d.get("sideBoard") or [], side_)):
                for c in src:
                    c = {**c, "name": re.sub(r"<[^>]+>", "", c["name"]).strip()}  # "Elas <i>il</i>-Kor"
                    oid = resolve(c["name"], cutoff)
                    if oid is None:
                        unresolved.add(c["name"])
                    dst.append([int(c["quantity"]), oid, resolve.name(oid) if oid else c["name"]])
            lim = fmt.lower() == "limited" or any(w in fmt.lower() for w in ("draft", "sealed"))  # "Dominaria United Draft"
            deck = {"player": st["player"], "placing": st["place"],
                    "archetype": None if lim else d.get("deckArchetype"), "format": fmt,
                    "title": f'{d.get("event") or e["name"]}: {d.get("deckArchetype") or d["playerName"]}',
                    "main": main_, "side": side_, "limited": lim,
                    "source_url": page_url, "source": "magic.gg"}
            deck["fidelity"] = fidelity(deck)
            rec["decks"].append(deck)
            have.add((st["place"], fmt.lower()))
            added += 1
        rec["decks"].sort(key=lambda x: x["placing"])
        rec["unresolved"] = sorted(set(rec.get("unresolved", [])) | unresolved)
        rec["fuzzy"] = {**rec.get("fuzzy", {}), **resolve.fuzzy}
        resolve.fuzzy = {}
        with open(p, "w") as f:
            json.dump(rec, f, indent=1, ensure_ascii=False)
        total += added
        print(f"{eid:42} slug={slug} lists={len(entries)} standings={len(rec['standings'])} added={added} "
              f"unresolved={sorted(unresolved)[:4]} unmatched={unmatched}", flush=True)
    print(f"added {total} decks from magic.gg")


if __name__ == "__main__":
    main()
