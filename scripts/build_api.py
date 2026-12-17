"""Build the public data API: static, read-only JSON under site/public/api/v1, plus bulk downloads.

Runs after export_site.py and build_trivia.py. Everything is derived from the site's exported data, so the API
and the site never disagree.

Stable deck ids: "<event id>/<player id>/<format>", e.g. "2026-world-championship/stefan-schutz/standard".
They come from what the deck is, not where it sits in a file, so adding or reordering lists never changes an id.
The same id is written into the site's event files ("id" on each deck).

Layout (all JSON unless noted):
  api/v1/index.json                 what's here, counts, sources, licence status
  api/v1/events.json                every event
  api/v1/events/<id>.json           one event: formats, standings, bracket, deck summaries
  api/v1/events/<id>/decks.json     every published deck of the event, with its cards
  api/v1/players.json               every player with a Top 8 or a published deck
  api/v1/openapi.json               OpenAPI 3.1 description
  api/v1/bulk/spikeweaver.sqlite.gz events, decks, deck_cards, standings, players, cards
  api/v1/bulk/*.csv(.gz)            the same tables as CSV
"""
import csv, datetime, glob, gzip, io, json, os, re, shutil, sqlite3, sys, unicodedata
from urllib.parse import urlparse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
D = lambda *p: os.path.join(ROOT, *p)
DATA = D("site", "public", "data")
OUT = D("site", "public", "api", "v1")
VERSION = "1.0.0-beta"

SOURCES = {
    "magic.gg": "magic.gg (Wizards of the Coast)",
    "magic.wizards.com": "Wizards of the Coast coverage",
    "www.wizards.com": "Wizards of the Coast coverage",
    "web.archive.org": "Wizards of the Coast coverage, via the Internet Archive",
    "mtg.wiki": "MTG Wiki",
    "www.mtgtop8.com": "MTGTop8",
    "mtgtop8.com": "MTGTop8",
}


def slug(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-") or "unknown"


def source_name(url, given=None):
    if given:
        return given
    host = urlparse(url or "").netloc
    return SOURCES.get(host, host or None)


def cards_of(rows):
    return [{"qty": q, "oracle_id": oid, "name": n} for q, oid, n in rows]


def dump(obj, *path):
    p = os.path.join(OUT, *path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)


def main():
    shutil.rmtree(OUT, ignore_errors=True)
    index = json.load(open(os.path.join(DATA, "index.json")))
    evmeta = {e["id"]: e for e in index["events"]}
    cards = json.load(open(D("build", "cards.json")))
    players = {p["id"]: p for p in json.load(open(D("data", "players.json")))}
    flags = {}
    if os.path.exists(D("build", "trivia_flags.json")):
        for f in json.load(open(D("build", "trivia_flags.json"))):
            flags[f["href"]] = f["problems"]

    events, decks, deck_cards, standings, used = [], [], [], [], set()
    seen_players = {}

    for path in sorted(glob.glob(os.path.join(DATA, "events", "*.json"))):
        if path.endswith(".day2.json"):
            continue
        ev = json.load(open(path))
        eid = ev["id"]
        d2path = path[:-5] + ".day2.json"
        d2 = json.load(open(d2path)) if os.path.exists(d2path) else None
        taken, ev_decks = set(), []

        def deck_id(d):
            pid = d.get("player_id") or slug(d["player"])
            base = f"{eid}/{pid}/{slug(d.get('format') or 'deck')}"
            k, n = base, 2
            while k in taken:  # same player, same format twice (e.g. a team's shared name): rare
                k, n = f"{base}-{n}", n + 1
            taken.add(k)
            return k

        groups = [("deck", ev.get("decks") or [])] + ([("day2", d2["decks"])] if d2 else [])
        for kind, ds in groups:
            for d in ds:
                d["id"] = deck_id(d)
                pid = d.get("player_id") or slug(d["player"])
                seen_players.setdefault(pid, {"id": pid, "name": d["player"], "decks": 0})["decks"] += 1
                rec = {
                    "id": d["id"], "event_id": eid, "stage": d["stage"],
                    "player": d["player"], "player_id": d.get("player_id"),
                    "place": d.get("placing") if kind == "deck" else d.get("place"),
                    "points": d.get("points"),
                    "archetype": d.get("archetype"), "family": d.get("family"),
                    "format": d.get("format"), "format_type": d.get("type"), "limited": d.get("limited"),
                    "fidelity": d.get("fidelity"),
                    "source": source_name(d.get("source_url"), d.get("source")), "source_url": d.get("source_url"),
                    "problems": flags.get(f"event/{eid}/{kind}/{d['i']}", []),
                }
                ev_decks.append({**rec, "main": cards_of(d["main"]), "side": cards_of(d["side"])})
                decks.append({**rec, "_i": d["i"]})
                for sec in ("main", "side"):
                    for q, oid, n in d[sec]:
                        deck_cards.append((d["id"], sec, q, oid, n))
                        if oid:
                            used.add(oid)
        # write the ids back so the site and the API share them
        if ev.get("decks"):
            json.dump(ev, open(path, "w"), separators=(",", ":"), ensure_ascii=False)
        if d2:
            json.dump(d2, open(d2path, "w"), separators=(",", ":"), ensure_ascii=False)

        m = evmeta.get(eid, {})
        for s in ev.get("standings") or []:
            standings.append({"event_id": eid, "place": s.get("place"), "player": s.get("player"),
                              "player_id": s.get("player_id"), "archetype": s.get("archetype")})
        summary = {k: ev.get(k) for k in ("id", "name", "date", "year", "kind", "location", "country", "players", "winner")}
        summary.update({
            "formats": [{"label": f["label"], "type": f["type"], "sets": [s["code"] for s in f.get("sets", [])],
                         "banned": f.get("banned", []), "restricted": f.get("restricted", [])} for f in ev.get("formats") or []],
            "playoff_format": ev.get("playoff"),
            "top8_decks": sum(1 for d in ev_decks if d["stage"] != "day2"),
            "day2_decks": sum(1 for d in ev_decks if d["stage"] == "day2"),
            "source_url": ev.get("source_url") or m.get("source_url"),
        })
        events.append(summary)
        dump({**summary, "standings": ev.get("standings") or [], "bracket": ev.get("bracket") or [],
              "decks": [{k: d[k] for k in ("id", "stage", "player", "player_id", "place", "archetype", "format")} for d in ev_decks]},
             "events", eid + ".json")
        if ev_decks:
            dump({"event_id": eid, "decks": ev_decks}, "events", eid, "decks.json")

    # events with no published decks are still events
    have = {e["id"] for e in events}
    for e in index["events"]:
        if e["id"] not in have:
            s = {k: e.get(k) for k in ("id", "name", "date", "year", "kind", "location", "country", "players", "winner")}
            s.update({"formats": [], "playoff_format": None, "top8_decks": 0, "day2_decks": 0, "source_url": e.get("source_url")})
            events.append(s)
            dump({**s, "standings": [], "bracket": [], "decks": []}, "events", e["id"] + ".json")
    events.sort(key=lambda e: (e["date"] or "", e["id"]))

    plist = []
    for pid in sorted(set(players) | set(seen_players)):
        p = players.get(pid)
        plist.append({"id": pid, "name": (p or seen_players[pid])["name"], "aliases": (p or {}).get("aliases", []),
                      "top8s": (p or {}).get("top8s", []), "decks": seen_players.get(pid, {}).get("decks", 0)})

    audit(index, events, decks, cards)
    dump(events, "events.json")
    dump(plist, "players.json")

    # bulk: CSV and SQLite
    bulk = os.path.join(OUT, "bulk")
    os.makedirs(bulk, exist_ok=True)
    card_rows = [(o, cards[o]["name"], cards[o].get("mana"), cards[o].get("cmc"), cards[o].get("type"),
                  "".join(cards[o].get("colors") or [])) for o in sorted(used) if o in cards]
    tables = {
        "events": (["id", "name", "date", "kind", "location", "country", "players", "winner", "formats", "playoff_format", "source_url"],
                   [(e["id"], e["name"], e["date"], e["kind"], e["location"], e["country"], e["players"], e["winner"],
                     "; ".join(f["label"] for f in e["formats"]), e["playoff_format"], e["source_url"]) for e in events]),
        "decks": (["id", "event_id", "stage", "player", "player_id", "place", "points", "archetype", "family", "format",
                   "format_type", "limited", "fidelity", "source", "source_url", "problems"],
                  [tuple(d[k] for k in ("id", "event_id", "stage", "player", "player_id", "place", "points", "archetype", "family",
                                         "format", "format_type", "limited", "fidelity", "source", "source_url"))
                   + ("; ".join(d["problems"]),) for d in decks]),
        "deck_cards": (["deck_id", "section", "qty", "oracle_id", "name"], deck_cards),
        "standings": (["event_id", "place", "player", "player_id", "archetype"],
                      [tuple(s[k] for k in ("event_id", "place", "player", "player_id", "archetype")) for s in standings]),
        "players": (["id", "name", "top8_count", "decks"], [(p["id"], p["name"], len(p["top8s"]), p["decks"]) for p in plist]),
        "cards": (["oracle_id", "name", "mana_cost", "mana_value", "type_line", "colors"], card_rows),
    }
    sizes = {}
    for name, (cols, rows) in tables.items():
        buf = io.StringIO()
        w = csv.writer(buf, lineterminator="\n")
        w.writerow(cols)
        w.writerows(rows)
        data = buf.getvalue().encode()
        if len(data) > 2_000_000:
            fn = f"{name}.csv.gz"
            with open(os.path.join(bulk, fn), "wb") as f:
                f.write(gzip.compress(data, mtime=0))
        else:
            fn = f"{name}.csv"
            open(os.path.join(bulk, fn), "wb").write(data)
        sizes[fn] = os.path.getsize(os.path.join(bulk, fn))

    db_path = os.path.join(bulk, "spikeweaver.sqlite")
    db = sqlite3.connect(db_path)
    for name, (cols, rows) in tables.items():
        db.execute(f"CREATE TABLE {name} ({', '.join(cols)})")
        db.executemany(f"INSERT INTO {name} VALUES ({', '.join('?' * len(cols))})", rows)
    db.executescript("""
        CREATE INDEX deck_cards_deck ON deck_cards(deck_id);
        CREATE INDEX deck_cards_card ON deck_cards(oracle_id);
        CREATE INDEX decks_event ON decks(event_id);
        CREATE INDEX decks_player ON decks(player_id);
    """)
    db.commit(); db.close()
    with open(db_path, "rb") as f, open(db_path + ".gz", "wb") as g:
        g.write(gzip.compress(f.read(), mtime=0))
    os.remove(db_path)
    sizes["spikeweaver.sqlite.gz"] = os.path.getsize(db_path + ".gz")

    sources = {}
    for d in decks:
        if d["source"]:
            sources[d["source"]] = sources.get(d["source"], 0) + 1
    dump({
        "name": "Spike Weaver data API",
        "version": VERSION,
        "generated": datetime.date.today().isoformat(),
        "about": "Pro Tour, World Championship and other professional Magic: The Gathering events since 1996: "
                 "events, standings, Top 8 brackets, and every published decklist we could recover, with each deck's source.",
        "counts": {"events": len(events), "decks": len(decks), "top8_and_playoff_decks": sum(d["stage"] != "day2" for d in decks),
                   "day2_decks": sum(d["stage"] == "day2" for d in decks), "players": len(plist),
                   "players_with_decks": sum(1 for p in plist if p["decks"]), "cards": len(card_rows)},
        "endpoints": {
            "events": "events.json",
            "event": "events/{event_id}.json",
            "event_decks": "events/{event_id}/decks.json",
            "players": "players.json",
            "openapi": "openapi.json",
            "bulk": {k: f"bulk/{k}" for k in sorted(sizes)},
        },
        "bulk_bytes": sizes,
        "licence_file": "https://github.com/ilind1986/pt-archive/blob/main/LICENSE-DATA.md",
        "ids": "Deck ids are '<event_id>/<player_id>/<format>' and stay the same between builds. Cards use Scryfall oracle ids.",
        "fields": {
            "stage": "top8: the playoff deck; swiss: a Top 8 player's deck from a Swiss-round format; day2: a published Day 2 list",
            "fidelity": "complete, maindeck-only, partial or reconstructed, as the source allows",
            "problems": "checks a list fails (impossible card counts, unread cards, short main deck); kept as published, not corrected",
        },
        "sources": dict(sorted(sources.items(), key=lambda kv: -kv[1])),
        "licence": {
            "name": "CC BY-NC-SA 4.0",
            "url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
            "attribution": "Spike Weaver (https://ilind1986.github.io/pt-archive/), compiled from MTG Wiki (CC BY-NC-SA 4.0), "
                           "Wizards of the Coast coverage, magic.gg and MTGTop8; card data from Scryfall.",
            "note": "Free to use, share and adapt for non-commercial purposes, with credit, under the same licence. "
                    "Card data comes from Scryfall and follows Scryfall's terms: no paywalls, and don't imply their endorsement. "
                    "Magic: The Gathering is (c) Wizards of the Coast; this is unofficial Fan Content permitted under the "
                    "Fan Content Policy, not approved or endorsed by Wizards.",
        },
    }, "index.json")
    dump(openapi(), "openapi.json")
    print(f"api: {len(events)} events, {len(decks)} decks, {len(plist)} players, {len(deck_cards)} deck-card rows; "
          + ", ".join(f"{k} {v / 1e6:.1f} MB" for k, v in sizes.items() if v > 1e6))


def audit(index, events, decks, cards):
    """site/public/data/audit.json: what a person should check by hand, and what's still missing."""
    import difflib
    names = sorted({c["name"] for c in cards.values()})
    names_set = set(names)
    evname = {e["id"]: e["name"] for e in index["events"]}
    route = lambda d: (f"event/{d['event_id']}/{'day2' if d['stage'] == 'day2' else 'deck'}/"
                       + str(d["_i"]))
    flagged = []
    for d in decks:
        if not d["problems"]:
            continue
        fixes = {}
        for p in d["problems"]:
            m = re.match(r"unread card: (.+) \((main|side)\)$", p)
            if m:
                if m.group(1) in names_set:
                    fixes[m.group(1)] = "a real card, but printed after this event: the source likely means another card"
                    continue
                close = difflib.get_close_matches(m.group(1), names, n=1, cutoff=0.75)
                if close:
                    fixes[m.group(1)] = f"perhaps {close[0]}"
        flagged.append({"id": d["id"], "e": d["event_id"], "event": evname.get(d["event_id"]), "player": d["player"],
                        "stage": d["stage"], "href": route(d), "source_url": d["source_url"], "problems": d["problems"],
                        "suggest": fixes})
    partial = [{"id": d["id"], "e": d["event_id"], "event": evname.get(d["event_id"]), "player": d["player"],
                "place": d["place"], "fidelity": d["fidelity"], "href": route(d), "source_url": d["source_url"]}
               for d in decks if d["stage"] != "day2" and d["fidelity"] != "complete"]
    today = datetime.date.today().isoformat()
    short_top8, no_day2 = [], []
    for e in index["events"]:
        if e["date"] > today:
            continue
        cut = e.get("cut") or 8
        have = e.get("with_deck") or 0
        if have < cut:
            short_top8.append({"e": e["id"], "event": e["name"], "year": e["year"], "have": have, "cut": cut,
                               "source_url": e.get("source_url")})
        if not e.get("day2") and (e.get("players") or 0) > 64:
            no_day2.append({"e": e["id"], "event": e["name"], "year": e["year"], "players": e.get("players")})
    small_day2 = [{"e": e["id"], "event": e["name"], "year": e["year"], "lists": e["day2"]["field"],
                   "day2_players": e["day2"].get("players"), "rule": e["day2"].get("rule")}
                  for e in index["events"] if e.get("day2") and e["day2"].get("players")
                  and e["day2"]["field"] < 0.5 * e["day2"]["players"]]
    out = {"generated": today, "flagged": flagged, "partial": partial, "short_top8": short_top8,
           "no_day2": no_day2, "thin_day2": small_day2}
    with open(os.path.join(DATA, "audit.json"), "w") as f:
        json.dump(out, f, separators=(",", ":"), ensure_ascii=False)
    print(f"audit: {len(flagged)} flagged, {len(partial)} partial Top 8 lists, {len(short_top8)} events short of Top 8 lists, "
          f"{len(no_day2)} without Day 2 lists, {len(small_day2)} with under half their Day 2 lists")


def openapi():
    ref = lambda n: {"$ref": f"#/components/schemas/{n}"}
    ok = lambda schema, desc: {"200": {"description": desc, "content": {"application/json": {"schema": schema}}}}
    path_id = {"name": "event_id", "in": "path", "required": True, "schema": {"type": "string"}, "example": "2026-world-championship"}
    card = {"type": "object", "properties": {"qty": {"type": "integer"}, "oracle_id": {"type": ["string", "null"]}, "name": {"type": "string"}}}
    s = lambda t, **k: {"type": t, **k}
    nul = lambda t: {"type": [t, "null"]}
    return {
        "openapi": "3.1.0",
        "info": {"title": "Spike Weaver data API", "version": VERSION,
                 "description": "Static, read-only JSON. No key, no rate limit; please cache, and use the bulk files for analysis."},
        "servers": [{"url": "https://ilind1986.github.io/pt-archive/api/v1"}],
        "paths": {
            "/events.json": {"get": {"summary": "Every event", "responses": ok(s("array", items=ref("Event")), "Events by date")}},
            "/events/{event_id}.json": {"get": {"summary": "One event", "parameters": [path_id],
                                                "responses": ok(ref("EventDetail"), "The event, its standings, bracket and deck summaries")}},
            "/events/{event_id}/decks.json": {"get": {"summary": "Every published deck of an event", "parameters": [path_id],
                                                      "responses": ok(s("object", properties={"event_id": s("string"), "decks": s("array", items=ref("Deck"))}), "Decks with cards")}},
            "/players.json": {"get": {"summary": "Every player", "responses": ok(s("array", items=ref("Player")), "Players")}},
        },
        "components": {"schemas": {
            "Event": s("object", properties={
                "id": s("string"), "name": s("string"), "date": s("string", format="date"), "year": s("integer"),
                "kind": nul("string"), "location": nul("string"), "country": nul("string"), "players": nul("integer"),
                "winner": nul("string"), "formats": s("array", items=s("object")), "playoff_format": nul("string"),
                "top8_decks": s("integer"), "day2_decks": s("integer"), "source_url": nul("string")}),
            "EventDetail": {"allOf": [ref("Event"), s("object", properties={
                "standings": s("array", items=s("object")), "bracket": s("array", items=s("object")),
                "decks": s("array", items=s("object"))})]},
            "Deck": s("object", properties={
                "id": s("string", example="2026-world-championship/stefan-schutz/standard"), "event_id": s("string"),
                "stage": s("string", enum=["top8", "swiss", "day2"]), "player": s("string"), "player_id": nul("string"),
                "place": nul("integer"), "points": nul("integer"), "archetype": nul("string"), "family": nul("string"),
                "format": nul("string"), "format_type": nul("string"), "limited": nul("boolean"), "fidelity": nul("string"),
                "source": nul("string"), "source_url": nul("string"), "problems": s("array", items=s("string")),
                "main": s("array", items=card), "side": s("array", items=card)}),
            "Player": s("object", properties={
                "id": s("string"), "name": s("string"), "aliases": s("array", items=s("string")),
                "top8s": s("array", items=s("object", properties={"event_id": s("string"), "place": s("integer")})),
                "decks": s("integer")}),
        }},
    }


if __name__ == "__main__":
    sys.exit(main())
