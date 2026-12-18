#!/usr/bin/env python3
"""Day 2 decklists MTGTop8 kept for events whose official pages are gone.

Players Tour Online 2-4 (2020): Wizards took the decklist pages down and the Internet Archive caught at most the first
page. Mythic Championship VII (2019): its lists were never on magic.wizards.com. MTGTop8 transcribed many of them.
Only players who reached Day 2 are kept: from magic.gg's round pairings (Players Tour Online) or its Day 2 standings
(MC VII). Lists already collected from archived Wizards pages stay; MTGTop8 adds the players they lack.

Politeness: MTGTop8 asks for 5 s between requests (fetch_mtgtop8.get does this; pages are cached).

  python3 -I scripts/fetch_day2_mtgtop8.py [--offline]
"""
import datetime, json, os, sys

sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import fidelity
import fetch_mtgtop8 as M
import fetch_day2_magicgg as F

OUT = os.path.join(ROOT, "data", "day2")
# archive id -> (MTGTop8 search date, MTGTop8's event name, magic.gg event slug, how Day 2 is known)
EVENTS = {
    "2020-players-tour-online-2-series-2": ("2020-06-13", "Players Tour Online 2", "players-tour-online-2", "pairings"),
    "2020-players-tour-online-3-series-2": ("2020-06-19", "Players Tour Online 3", "players-tour-online-3", "pairings"),
    "2020-players-tour-online-4-series-2": ("2020-06-19", "Players Tour Online 4", "players-tour-online-4", "pairings"),
    "2019-mythic-championship-vii": ("2019-12-06", "Mythic Championship VII Long Beach", "mythic-championship-vii",
                                     "news/mtg-arena-mythic-vii-day-two-standings"),
    # the archived Wizards pages stop at 1 MB, about 13 lists a page: MTGTop8 has the whole field
    "2022-neon-dynasty-championship": ("2022-03-11", ("Neon Dynasty Championship - Alchemy",
                                                      "Neon Dynasty Championship - Historic"),
                                       "neon-dynasty-championship", "pairings"),
    # the whole field was published (A-Z), so every list MTGTop8 kept belongs
    "2020-players-tour-americas-series-1": ("2020-02-07", ("PT Phoenix 2020",), None, "all"),
}


def main():
    events = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "events.json")))}
    resolve = Resolver()
    for eid, (date, name, slug, how) in EVENTS.items():
        ev_page = F.get(F.SITE + "events/" + slug) or "" if slug else ""
        cut_round, st_url, standings, day2 = None, None, [], None
        if how == "all":
            pass
        elif how == "pairings":
            cut_round, day2 = F.day2_cut(slug, ev_page)
            st_url, standings = F.final_standings([F.SITE + l.replace("\\u002F", "/") for l in
                                                   F.links(ev_page, r"news(?:\\u002F|/)[a-z0-9-]*final-standings")])
            if not standings:  # Players Tour Online: the last round's standings are the final ones
                rounds = sorted(set(F.links(ev_page, r"news(?:\\u002F|/)[a-z0-9-]*round-\d+-standings")),
                                key=lambda l: int(F.re.search(r"round-(\d+)", l).group(1)))
                if rounds:
                    st_url, standings = F.final_standings([F.SITE + rounds[-1].replace("\\u002F", "/")])
        else:
            st_url, standings = F.final_standings([F.SITE + how])
            day2 = {s["player"] for s in standings} or None
        names = name if isinstance(name, tuple) else (name,)
        rows = ([r for n in names for r in M.search(date, n, pages=30) if r["event"] == n] if isinstance(name, tuple)
                else [r for r in M.search(date) if r["event"] == name])
        path = os.path.join(OUT, eid + ".json")
        rec = json.load(open(path)) if os.path.exists(path) else None
        have = rec["decks"] if rec else []
        cutoff = (datetime.date.fromisoformat(events[eid]["date"]) + datetime.timedelta(days=3)).isoformat()
        unresolved, added = set(rec["unresolved"]) if rec else set(), 0
        for r in rows:
            if day2 is not None and not any(M.same_player(r["player"], p) for p in day2):
                continue
            if any(M.same_player(r["player"], d["player"]) for d in have):
                continue
            got = M.deck_text(r)
            if not got or sum(q for q, _ in got[0]) < 40:
                continue
            lists = []
            for src in got:
                out = []
                for q, card in src:
                    oid = resolve(card, cutoff)
                    if oid is None:
                        unresolved.add(card)
                    out.append([q, oid, resolve.name(oid) if oid else card])
                lists.append(out)
            st = next((s for s in standings if M.same_player(s["player"], r["player"])), None)
            deck = {"player": r["player"], "place": st["place"] if st else None, "points": st["points"] if st else None,
                    "archetype": r["deck"] or None, "format": r["format"], "main": lists[0], "side": lists[1],
                    "source_url": f"{M.BASE}event?e={r['e']}&d={r['d']}", "source": "MTGTop8"}
            deck["fidelity"] = fidelity({**deck, "limited": False})
            have.append(deck)
            added += 1
        for d in have:  # places for the Wizards lists too, now that standings are read
            st = next((s for s in standings if M.same_player(s["player"], d["player"])), None)
            if st and d.get("place") is None:
                d["place"], d["points"] = st["place"], st["points"]
        if not have:
            print(f"{eid:40} nothing kept from {len(rows)} MTGTop8 lists", flush=True)
            continue
        have.sort(key=lambda x: (x["place"] or 9999, x["player"]))
        n2 = len(day2) if day2 is not None else None
        cov = (rec or {}).get("coverage") or {}
        cov.update({
            "source": "MTGTop8" if not rec else (cov.get("source", "") if "MTGTop8" in cov.get("source", "")
                                                 else cov.get("source", "") + " + MTGTop8"),
            "event_page": cov.get("event_page") or (F.SITE + "events/" + slug if slug else None),
            "articles": list(dict.fromkeys((cov.get("articles") or []) + [f"{M.BASE}event?e={rows[0]['e']}"] if rows else cov.get("articles") or [])),
            "standings": st_url or cov.get("standings"), "published": len(have), "cut_round": cut_round or cov.get("cut_round"),
            "cut_known": day2 is not None or bool(cov.get("cut_known")),
            "day2_players": n2 if n2 is not None else cov.get("day2_players"), "partial": True,
            "rule": (cov.get("rule") if how == "all" and cov.get("rule") else
                     f"Day 2 players whose lists survive: the archived official pages are cut short, so these are the ones "
                     f"MTGTop8 transcribed{' plus those on archived Wizards pages' if rec else ''}"),
        })
        json.dump({"event_id": eid, "coverage": cov, "decks": have, "unresolved": sorted(unresolved),
                   "fuzzy": {**((rec or {}).get("fuzzy") or {}), **dict(resolve.fuzzy)}},
                  open(path, "w"), indent=1, ensure_ascii=False)
        resolve.fuzzy = {}
        print(f"{eid:40} mtgtop8={len(rows)} day2={n2} cut=r{cut_round} added={added} total={len(have)} "
              f"placed={sum(1 for d in have if d['place'])} unresolved={sorted(unresolved)[:4]}", flush=True)


if __name__ == "__main__":
    main()
