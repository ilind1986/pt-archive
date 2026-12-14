#!/usr/bin/env python3
"""Fill Top 8 decklists for 2019-2022 events whose lists were only published on Wizards' old coverage site.

Those pages (magic.wizards.com/en/events/coverage/... and /en/content/...) went offline when Wizards rebuilt the site
in 2022; the Internet Archive kept them. Each deck there is a "deck-group" block: an <h4> "Player - Archetype"
heading, the main deck under "sorted-by-overview-container" and the sideboard under "sorted-by-sideboard-container".

Only the Top 8 players' lists are taken (matched by name against the event's standings), and never in place of a
deck that is already there. Every deck links to the archived snapshot it came from.

Politeness: web.archive.org has no robots.txt restrictions. Requests share fetch_magicgg's cache and 5 s spacing.

  python3 -I scripts/fetch_wizards.py [--offline]
"""
import datetime, html, json, os, re, sys, urllib.parse

sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import fidelity
from fetch_magicgg import get, clean_name, find_standing

W = "https://magic.wizards.com/en/"
NEO = [f"{W}content/neon-dynasty-championship-{f}-decklists-{n}" for f in ("alchemy", "historic") for n in (1, 2, 3, 4)]
# archive event id -> [(Wizards page, format of its decks)]
PAGES = {
    "2019-mythic-championship-ii": [(W + "events/coverage/2019MC2/top-8-decklists-2019-04-27", "Modern")],
    "2019-mythic-championship-iii": [(W + "events/coverage/2019MC3/mythic-championship-iii-top-4-decklists", "Standard"),
                                     (W + "events/coverage/2019MC3/all-mythic-championship-iii-standard-decklists", "Standard")],
    "2020-players-tour-europe-series-1": [(W + "events/coverage/ptbrussels2020/top-8-decklists-players-tour-brussels-2020-02-01", "Pioneer")],
    "2020-players-tour-asia-pacific-series-1": [(W + "events/coverage/ptnagoya2020/top-8-decklists-players-tour-nagoya-2020-02-02", "Pioneer")],
    "2020-players-tour-americas-series-1": [(W + "events/coverage/ptphoenix2020/players-tour-phoenix-top-8-decklists-2020-02-08", "Pioneer")],
    "2022-neon-dynasty-championship": [(u, "Alchemy" if "alchemy" in u else "Historic") for u in NEO],
}
SOURCE = "Wizards coverage (archived)"


def snapshot(url):
    """(archived page body, snapshot url) for the archive's closest capture of url, or (None, None)."""
    meta = get("https://archive.org/wayback/available?url=" + urllib.parse.quote(url, safe=":/"))
    snap = (json.loads(meta or "{}").get("archived_snapshots") or {}).get("closest") or {}
    if snap.get("status") != "200":
        return None, None
    ts = snap["timestamp"]
    return get(f"https://web.archive.org/web/{ts}/{url}"), f"https://web.archive.org/web/{ts}/{url}"


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s)).strip()


def cards(block):
    return [(int(q), text(n)) for q, n in
            re.findall(r'card-count">\s*(\d+)\s*</span>\s*<span class="card-name">(.*?)</span>', block, re.S)]


def decks(page):
    """[(player, archetype, main, side)] for every deck-group on the page."""
    out = []
    for g in page.split('class="deck-group"')[1:]:
        h = re.search(r"<h4>(.*?)</h4>", g, re.S)
        if not h:
            continue
        head = text(h.group(1))
        player, _, arch = head.partition(" - ")
        player = clean_name(re.sub(r"\s*\([^)]*\)", "", player))  # "Kai Budde (Kai)": drop the Arena handle
        o, sb = g.find("sorted-by-overview-container"), g.find("sorted-by-sideboard-container")
        if o < 0:
            continue
        main = cards(g[o: sb if sb > o else None])
        side = cards(g[sb: g.find("sorted-by-color-container", sb) if g.find("sorted-by-color-container", sb) > 0 else None]) if sb > 0 else []
        out.append((player, arch.strip() or None, main, side))
    return out


def main():
    resolve = Resolver()
    events = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "events.json")))}
    total = 0
    for eid, pages in PAGES.items():
        p = os.path.join(ROOT, "data", "decks", eid + ".json")
        rec, e = json.load(open(p)), events[eid]
        rec["decks"] = [d for d in rec["decks"] if d.get("source") != SOURCE]  # re-runs replace earlier output
        have = {(d["placing"], (d.get("format") or "").lower()) for d in rec["decks"]}
        cutoff = (datetime.date.fromisoformat(e["date"]) + datetime.timedelta(days=3)).isoformat()
        added, unresolved, seen = 0, set(), 0
        for url, fmt in pages:
            page, snap = snapshot(url)
            if not page:
                print(f"{eid:42} not archived: {url}")
                continue
            for player, arch, main_, side_ in decks(page):
                seen += 1
                st, by_surname = find_standing(rec["standings"], "", player)
                if not st or by_surname or (st["place"], fmt.lower()) in have:
                    continue
                lists = ([], [])
                for src, dst in ((main_, lists[0]), (side_, lists[1])):
                    for q, name in src:
                        oid = resolve(name, cutoff)
                        if oid is None:
                            unresolved.add(name)
                        dst.append([q, oid, resolve.name(oid) if oid else name])
                deck = {"player": st["player"], "placing": st["place"], "archetype": arch, "format": fmt,
                        "title": f"{e['name']}: {arch or st['player']}", "main": lists[0], "side": lists[1],
                        "limited": False, "source_url": snap, "source": SOURCE}
                deck["fidelity"] = fidelity(deck)
                rec["decks"].append(deck)
                have.add((st["place"], fmt.lower()))
                added += 1
        rec["decks"].sort(key=lambda x: (x["placing"], x.get("format") or ""))
        rec["unresolved"] = sorted(set(rec.get("unresolved", [])) | unresolved)
        rec["fuzzy"] = {**rec.get("fuzzy", {}), **resolve.fuzzy}
        resolve.fuzzy = {}
        with open(p, "w") as f:
            json.dump(rec, f, indent=1, ensure_ascii=False)
        total += added
        print(f"{eid:42} decks on pages={seen} added={added} unresolved={sorted(unresolved)[:4]}", flush=True)
    print(f"added {total} decks from archived Wizards coverage")


if __name__ == "__main__":
    main()
