#!/usr/bin/env python3
"""Collect 1996-2018 Day 2 decklists from Wizards' coverage pages kept by the Internet Archive.

data/day2_archive_sources.json maps each event to its decklist pages (url = an archived capture, original = the
live URL, format, covers = which players the page holds, decks_seen). Which pages count as Day 2:
  - Constructed pages only: draft decks, national-team and side-event pages, features and samplings are skipped;
  - pages for players below the cut ("<18 points", "Day 1-only", "remaining players") are skipped whenever the event
    has a Day 2 page; where only whole-field pages survive, they are kept and the event is marked whole_field
    (the site says the Day 2 cut isn't marked).
A capture that comes back short of the page's known deck count is retried with the largest archived capture.

Writes data/day2/<event id>.json (never over a file from fetch_day2_magicgg or fetch_day2_wizards).

  python3 -I scripts/fetch_day2_archive.py [--offline] [event_id ...]
"""
import datetime, json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import fidelity
import old_pages as O

OUT = os.path.join(ROOT, "data", "day2")
SKIP = re.compile(r"(?i)hub page|duplicate|featured|sampling|handful|national team|team final|world team|silver showcase|"
                  r"player of the year|team series|6-0 drafters|drafters|one featured pod|name \+ archetype only|top 4 national")
LIMITED = re.compile(r"(?i)draft|sealed|booster|rochester")
BELOW = re.compile(r"(?i)<\s*1[58]|17 or fewer|day 1-only|remaining players|fewer points")
DAY2 = re.compile(r"(?i)\d-0|18\+|15\+|13\+|day 2|top \d+|\d-\d or better|or better|top standard decks|in the money|all \d+ players")
WHOLE = re.compile(r"(?i)complete|whole field|all decklists|all decks|all \w+ decks|all extended|all standard")


def pick(pages):
    keep = [p for p in pages if p.get("decks_seen") != 0 and not SKIP.search(p.get("covers") or "")
            and not LIMITED.search(p.get("format") or "") and not (p.get("format") or "").lower().startswith("team const")]
    if any(DAY2.search(p["covers"]) and not BELOW.search(p["covers"]) for p in keep):
        keep = [p for p in keep if not BELOW.search(p["covers"]) and not
                (WHOLE.search(p["covers"]) and not DAY2.search(p["covers"]))]
    whole = bool(keep) and not any(DAY2.search(p["covers"]) for p in keep)
    return keep, whole


def read(page_cfg):
    """(decks, capture used) for one page, retrying the largest capture when the chosen one looks cut short."""
    want = page_cfg.get("decks_seen") or 0
    url = page_cfg["url"]
    decks = O.any_decks(O.wb_raw(url) or "")
    if len(decks) < max(1, int(want * 0.9)) and page_cfg.get("original"):
        for ts, _ in O.captures(page_cfg["original"])[:3]:
            alt = f"https://web.archive.org/web/{ts}/{page_cfg['original']}"
            if alt == url:
                continue
            d2 = O.any_decks(O.wb_raw(alt) or "")
            if len(d2) > len(decks):
                decks, url = d2, alt
            if len(decks) >= want:
                break
    return decks, url


def main():
    O.OFFLINE = "--offline" in sys.argv
    only = [a for a in sys.argv[1:] if not a.startswith("--")]
    cfg = json.load(open(os.path.join(ROOT, "data", "day2_archive_sources.json")))
    events = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "events.json")))}
    resolve = Resolver()
    os.makedirs(OUT, exist_ok=True)
    total = 0
    for eid, c in sorted(cfg.items()):
        if (only and eid not in only) or eid not in events:
            continue
        path = os.path.join(OUT, eid + ".json")
        if os.path.exists(path) and json.load(open(path))["coverage"].get("collector") != "archive":
            continue
        pages, whole = pick(c.get("pages") or [])
        if not pages:
            continue
        e = events[eid]
        cutoff = (datetime.date.fromisoformat(e["date"]) + datetime.timedelta(days=3)).isoformat()
        decks, used, seen, unresolved, short = [], [], set(), set(), []
        for pc in pages:
            found, url = read(pc)
            used.append(url)
            if pc.get("decks_seen") and len(found) < pc["decks_seen"] * 0.9:
                short.append(f"{len(found)}/{pc['decks_seen']}")
            fmt = pc.get("format") or ""
            for player, arch, pts, main_, side_ in found:
                if (player.lower(), fmt) in seen:
                    continue
                seen.add((player.lower(), fmt))
                lists = []
                for src in (main_, side_):
                    out = []
                    for q, name in src:
                        oid = resolve(name, cutoff)
                        if oid is None:
                            unresolved.add(name)
                        out.append([q, oid, resolve.name(oid) if oid else name])
                    lists.append(out)
                deck = {"player": player, "place": None, "points": pts, "archetype": arch, "format": fmt,
                        "main": lists[0], "side": lists[1], "source_url": url, "source": "Wizards coverage (archived)"}
                deck["fidelity"] = fidelity({**deck, "limited": False})
                decks.append(deck)
        if not decks:
            print(f"{eid:40} nothing read from {len(pages)} pages", flush=True)
            continue
        decks.sort(key=lambda x: (-(x["points"] or 0), x["player"]))
        covers = list(dict.fromkeys(re.sub(r",? split.*$|,? (players )?[A-Z]-[A-Z]\b.*$|\s*\(\d of \d\)", "", p["covers"]).strip() for p in pages))
        rule = "; ".join(covers)
        cov = {"source": "Wizards coverage (archived)", "collector": "archive", "event_page": used[0], "articles": used,
               "standings": None, "published": len(decks), "cut_round": None, "cut_known": False,
               "day2_players": None, "rule": rule, "whole_field": whole, "short_pages": short}
        json.dump({"event_id": eid, "coverage": cov, "decks": decks, "unresolved": sorted(unresolved),
                   "fuzzy": dict(resolve.fuzzy)}, open(path, "w"), indent=1, ensure_ascii=False)
        resolve.fuzzy = {}
        total += len(decks)
        print(f"{eid:40} pages={len(pages)} decks={len(decks)} whole={whole} short={short} unresolved={len(unresolved)} "
              f"{sorted(unresolved)[:3]}", flush=True)
    print(f"{total} Day 2 decks from the archived coverage map")


if __name__ == "__main__":
    main()
