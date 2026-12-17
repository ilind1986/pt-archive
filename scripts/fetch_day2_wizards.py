#!/usr/bin/env python3
"""Collect Day 2 decklists from Wizards' old coverage pages (kept by the Internet Archive), as listed in
data/day2_sources.json: {event id: {pages, format | format_by_url, covers, pairings?}}.

Each page is read with fetch_wizards' parser ("deck-group" blocks: "Player - Archetype", main deck, sideboard).
When the event has a magic.gg page with round pairings ("pairings": its slug), only the players paired after the
Day 2 cut are kept, and the final standings give places and points; otherwise every list on the pages is kept and
the site shows the pages' own description ("covers").

Never replaces a magic.gg Day 2 file (fetch_day2_magicgg), which is the primary source where it exists.
Requests share fetch_magicgg's cache and spacing; the Internet Archive has no robots.txt restrictions.

  python3 -I scripts/fetch_day2_wizards.py [--offline] [event_id ...]
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import fidelity
import fetch_wizards as W
import old_pages as O
import fetch_day2_magicgg as F
from fetch_mtgtop8 import same_player

OUT = os.path.join(ROOT, "data", "day2")


def main():
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    O.OFFLINE = "--offline" in sys.argv
    cfg = {k: v for k, v in json.load(open(os.path.join(ROOT, "data", "day2_sources.json"))).items() if not k.startswith("_")}
    events = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "events.json")))}
    resolve = Resolver()
    os.makedirs(OUT, exist_ok=True)
    total = 0
    for eid, c in cfg.items():
        if only and eid not in only:
            continue
        path = os.path.join(OUT, eid + ".json")
        if os.path.exists(path) and json.load(open(path))["coverage"].get("source") == "magic.gg":
            print(f"{eid:44} skipped: magic.gg has this event")
            continue
        e = events[eid]
        found, snaps = [], []
        for url in c["pages"]:
            # the largest archived capture: later captures of these pages are often cut off after 13-24 decks
            best, snap = [], None
            for ts, _ in O.captures(url)[:3]:
                cand = f"https://web.archive.org/web/{ts}/{url}"
                got = W.decks(O.wb_raw(cand) or "")
                if len(got) > len(best):
                    best, snap = got, cand
            if not snap:
                continue
            snaps.append(snap)
            fmt = c.get("format") or next((v for k, v in c.get("format_by_url", {}).items() if k in url), "")
            found += [(p, a, m, s, fmt, snap) for p, a, m, s in best]
        day2, standings, cut_round, st_url = None, [], None, None
        if c.get("pairings"):
            ev_page = F.get(F.SITE + "events/" + c["pairings"]) or ""
            if ev_page:
                cut_round, day2 = F.day2_cut(c["pairings"], ev_page)
                st_url, standings = F.final_standings([F.SITE + l.replace("\\u002F", "/") for l in
                                                       F.links(ev_page, r"news(?:\\u002F|/)[a-z0-9-]*final-standings")])
        cutoff = (datetime.date.fromisoformat(e["date"]) + datetime.timedelta(days=3)).isoformat()
        decks, unresolved, seen = [], set(), set()
        for player, arch, main_, side_, fmt, snap in found:
            if day2 is not None and not any(same_player(player, p) for p in day2):
                continue
            if (player, fmt) in seen:
                continue
            seen.add((player, fmt))
            lists = []
            for src in (main_, side_):
                out = []
                for q, name in src:
                    oid = resolve(name, cutoff)
                    if oid is None:
                        unresolved.add(name)
                    out.append([q, oid, resolve.name(oid) if oid else name])
                lists.append(out)
            st = next((s for s in standings if same_player(s["player"], player)), None)
            deck = {"player": player, "place": st["place"] if st else None, "points": st["points"] if st else None,
                    "archetype": arch, "format": fmt, "main": lists[0], "side": lists[1],
                    "source_url": snap, "source": "Wizards coverage (archived)"}
            deck["fidelity"] = fidelity({**deck, "limited": False})
            decks.append(deck)
        if not decks:
            print(f"{eid:44} nothing found on {len(c['pages'])} pages ({len(snaps)} archived)")
            continue
        decks.sort(key=lambda x: (x["place"] or 9999, x["player"]))
        rule = (f"players paired in round {cut_round}, the first round after the Day 2 cut, among the lists the pages hold"
                if day2 is not None else c.get("covers", "every list on the pages"))
        cov = {"source": "Wizards coverage (archived)", "event_page": snaps[0], "articles": snaps, "standings": st_url,
               "published": len(found), "cut_round": cut_round, "cut_known": day2 is not None,
               "day2_players": len(day2) if day2 is not None else None, "rule": rule, "covers": c.get("covers"),
               "partial": bool(re.search(r"taken down|lost|cut short", c.get("covers") or "")) or len(snaps) < len(c["pages"])}
        json.dump({"event_id": eid, "coverage": cov, "decks": decks, "unresolved": sorted(unresolved),
                   "fuzzy": dict(resolve.fuzzy)}, open(path, "w"), indent=1, ensure_ascii=False)
        resolve.fuzzy = {}
        total += len(decks)
        print(f"{eid:44} pages={len(snaps)}/{len(c['pages'])} lists={len(found)} day2={cov['day2_players']} "
              f"kept={len(decks)} unresolved={sorted(unresolved)[:4]}", flush=True)
    print(f"{total} Day 2 decks from archived Wizards coverage")


if __name__ == "__main__":
    main()
