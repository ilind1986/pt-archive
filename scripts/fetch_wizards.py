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
from fetch_mtgtop8 import same_player
from parse_decks import members, kind, same_kind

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

# ---- 1999-2007 coverage: older page layouts ----
OLD = {  # archive event id -> (format, archived Wizards pages; final-draft pages first)
    "1999-pt-london": ("Booster Draft", [
        "https://web.archive.org/web/20000418043408/http://www.wizards.com:80/international/sideboard/ptlondon99/top8.decks.asp",
        "https://web.archive.org/web/20000418081434/http://www.wizards.com:80/international/sideboard/ptlondon99/top8.decks2.asp",
    ]),
    "1999-pt-washington-d-c": ("Team Rochester Draft", [
        "https://web.archive.org/web/20010810093530/http://www.wizards.com:80/sideboard/article.asp?x=PTDC9900/finaldecks",
        "https://web.archive.org/web/20010810094912/http://www.wizards.com:80/sideboard/article.asp?x=PTDC9900/semidecks",
    ]),
    "2000-los-angeles": ("Booster Draft", [
        "https://web.archive.org/web/20011102223310/http://www.wizards.com:80/sideboard/article.asp?x=PTLA9900/top8decks",
    ]),
    "2000-pt-new-york-team": ("Team Rochester Draft", [
        "https://web.archive.org/web/20011102234515/http://www.wizards.com:80/sideboard/article.asp?x=PTNY0001/882t4deckpotato",
        "https://web.archive.org/web/20020522040459/http://www.wizards.com:80/sideboard/article.asp?x=PTNY0001/880t4deckcat",
        "https://web.archive.org/web/20011102234333/http://www.wizards.com:80/sideboard/article.asp?x=PTNY0001/881t4deckaces",
        "https://web.archive.org/web/20011102231621/http://www.wizards.com:80/sideboard/article.asp?x=PTNY0001/879t4deckdus",
    ]),
    "2001-pt-new-york": ("Team Rochester Draft", [
        "https://web.archive.org/web/20011108074641/http://www.wizards.com:80/sideboard/article.asp?x=PTNY01%5c670finalsdecks",
        "https://web.archive.org/web/20011118134135/http://wizards.com:80/sideboard/article.asp?x=ptny01%5c692sfdecks",
    ]),
    "2002-pt-boston": ("Team Rochester Draft", [
        "https://web.archive.org/web/20021021140902/http://www.wizards.com:80/default.asp?x=sideboard/ptbos02/findraft",
        "https://web.archive.org/web/20021021141415/http://www.wizards.com:80/default.asp?x=sideboard/ptbos02/sf1",
        "https://web.archive.org/web/20021021141500/http://www.wizards.com:80/default.asp?x=sideboard/ptbos02/sf2",
    ]),
    "2003-pt-boston": ("Team Rochester Draft", [
        "https://web.archive.org/web/20030924213739/http://www.wizards.com:80/default.asp?x=sideboard/ptbos03/findr",
        "https://web.archive.org/web/20030924213203/http://www.wizards.com:80/default.asp?x=sideboard/ptbos03/sf1dr",
        "https://web.archive.org/web/20031018042625/http://www.wizards.com:80/default.asp?x=sideboard/ptbos03/sf2dr",
    ]),
    "2004-pt-kobe": ("Block Constructed", [
        "https://web.archive.org/web/20040308055301/http://www.wizards.com:80/default.asp?x=mtgevent/ptkob04/top8decks",
    ]),
    "2004-pt-seattle": ("Team Rochester Draft", [
        "https://web.archive.org/web/20040826105432/http://www.wizards.com:80/default.asp?x=mtgevent/ptsea04/fdraft",
        "https://web.archive.org/web/20040826105435/http://www.wizards.com:80/default.asp?x=mtgevent/ptsea04/sfdr1a",
        "https://web.archive.org/web/20040826105134/http://www.wizards.com:80/default.asp?x=mtgevent/ptsea04/sfdr2",
    ]),
    "2005-pt-atlanta": ("Team Rochester Draft", [
        "https://web.archive.org/web/20090602084630/https://www.wizards.com/Magic/Magazine/Events.aspx?x=mtgevent/ptatl05/drfin",
        "https://web.archive.org/web/20090602084444/https://www.wizards.com/Magic/Magazine/Events.aspx?x=mtgevent/ptatl05/dr4",
        "https://web.archive.org/web/20090602084645/https://www.wizards.com/Magic/Magazine/Events.aspx?x=mtgevent/ptatl05/dr5",
    ]),
    "2006-pt-charleston": ("Team Block Constructed", [
        "https://web.archive.org/web/20070826100810/http://www.wizards.com:80/default.asp?x=mtgevent/ptcha06/t8decks",
        "https://web.archive.org/web/20070221062633/http://www.wizards.com:80/default.asp?x=mtgevent/ptcha06/decks",
    ]),
    "2007-pt-san-diego": ("Two-Headed Giant Booster Draft", [
        "https://web.archive.org/web/20070705052636/http://www.wizards.com:80/default.asp?x=mtgevent/ptsdg07/t4decks",
    ]),
    "2007-pt-valencia": ("Extended", [
        "https://web.archive.org/web/20071016040713/http://www.wizards.com:80/default.asp?x=mtgevent/ptval07/top8decklist",
    ]),
}

def tokens(page):
    """('tr',) / ('td', colspan) / ('text', line) in page order."""
    t = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", page)
    out = []
    for m in re.finditer(r"(?is)<tr\b[^>]*>|<td\b([^>]*)>|<br\s*/?>|</(?:tr|td|th|div|p|h\d|pre|li|table)>|\n|<[^>]+>|[^<\n]+", t):
        g = m.group(0)
        if re.match(r"(?i)<tr\b", g):
            out.append(("tr",))
        elif re.match(r"(?i)<td\b", g):
            cs = re.search(r'colspan="?(\d+)', m.group(1) or "", re.I)
            out.append(("td", int(cs.group(1)) if cs else 1))
        elif g.startswith("<") or g == "\n":
            if re.match(r"(?i)<br|</|\n", g):
                out.append(("nl",))
        else:
            out.append(("raw", g))
    # join raw text into lines
    res, buf = [], ""
    for tk in out + [("nl",)]:
        if tk[0] == "raw":
            buf += tk[1]
            continue
        line = re.sub(r"\s+", " ", html.unescape(buf).replace("\xa0", " ")).strip()
        if line:
            res.append(("text", line))
        buf = ""
        if tk[0] != "nl":
            res.append(tk)
    # "Main" / "Deck" split over two lines (Sideboard Online 2001)
    fixed = []
    for tk in res:
        if tk == ("text", "Deck") and fixed and fixed[-1] == ("text", "Main"):
            fixed[-1] = ("text", "Main Deck")
        else:
            fixed.append(tk)
    return fixed

CARD = re.compile(r"^(\d{1,2})\s*x?\s+([A-Z\"'À-Þ].{1,45}?)\s*$")
NUM = re.compile(r"^\d{1,2}$")
TOTAL = re.compile(r"(?i)^\d+\s+(cards?|lands?|creatures?|other spells|spells|non-?creature|instants|sorceries|artifacts?|enchantments?)\b")

def old_decks(page, people):
    """[(person, main, side)] for every deck on an old Wizards page headed by one of `people`."""
    toks = tokens(page)
    out, cur = [], None
    col = None          # column mode: [main columns, td index in current row, in cards row?]
    i = 0
    while i < len(toks):
        tk = toks[i]
        if tk[0] == "tr":
            if col is not None:
                if col[1] >= 0 and cur is not None and (cur["main"] or cur["side"]):
                    cur = None; col = None  # column layout: a deck's cards fill one table row
                else:
                    col[1] = -1
        elif tk[0] == "td":
            if col is not None:
                col[1] += tk[1]
        else:
            l = tk[1]
            who = None
            if len(l) <= 80 and not CARD.match(l) and not NUM.match(l):
                head = re.split(r"\s+[-–(,]\s*|\s*\(|,", l)[0].strip()
                who = next((p for p in people if same_player(p, head)), None)
            elif len(l) > 80 and re.search(r"[.:]\s+\S", l):
                # a page that runs its intro straight into the first player's name: "...on Saturday. Paul Rietzl"
                tail = re.split(r"[.:]\s+", l)[-1].strip()
                who = next((p for p in people if len(tail) <= 40 and same_player(p, tail)), None)
            if True:
                if who:
                    cur = {"who": who, "main": [], "side": [], "sb": False}
                    out.append(cur); col = None; i += 1; continue
            if cur is not None:
                if l == "Main Deck" and (cur["main"] or cur["side"]):  # the next deck's table: this one is done
                    cur = None; col = None; i += 1; continue
                if l == "Main Deck":
                    # column layout when "Sideboard" heads another cell of this same row
                    j, span = i + 1, None
                    k = i - 1
                    while k >= 0 and toks[k][0] != "td": k -= 1
                    span = toks[k][1] if k >= 0 else 1
                    while j < len(toks) and toks[j][0] != "tr":
                        if toks[j] == ("text", "Sideboard"):
                            col = [span, -1]; break
                        j += 1
                    i += 1; continue
                if re.match(r"(?i)^(sideboard|unused cards)\b", l) and col is None:
                    cur["sb"] = True; i += 1; continue
                q = n = None
                m = CARD.match(l)
                if m:
                    q, n = int(m.group(1)), m.group(2)
                elif NUM.match(l):  # count and name in separate cells
                    nxt = next((t for t in toks[i + 1:i + 4] if t[0] == "text"), None)
                    if nxt and not NUM.match(nxt[1]) and not TOTAL.match(nxt[1]) and re.match(r"[A-Z\"'À-Þ]", nxt[1]) and len(nxt[1]) <= 45:
                        q, n = int(l), nxt[1]
                        i = toks.index(nxt, i + 1)
                elif col is not None and col[1] >= 0 and re.match(r"[A-Z\"'\u00c0-\u00de][^0-9]{1,44}$", l) \
                        and l not in ("Main Deck", "Sideboard") and not re.match(r"(?i)^(champion|finalist|seat|team)\b", l):
                    q, n = 1, l  # Sideboard Online leaves out the count for single copies
                if q and not TOTAL.match(f"{q} {n}") and n not in ("Main Deck", "Sideboard"):
                    side = (col[1] >= col[0]) if col is not None and col[1] >= 0 else cur["sb"]
                    (cur["side"] if side else cur["main"]).append((q, n.strip()))
        i += 1
    return [(d["who"], d["main"], d["side"]) for d in out if sum(q for q, _ in d["main"]) >= 20]


# Mixed-format Pro Tours whose Top 8 was a draft: the Constructed decks the Top 8 players used in the Swiss.
# (archive event id -> [(format, archived Wizards page)])
SWISS = {
    "2009-pt-honolulu": [("Block Constructed", "http://web.archive.org/web/20130702080528/https://www.wizards.com/magic/magazine/article.aspx?x=mtg/daily/eventcoverage/pthon09/top8bcd")],
    "2010-pt-san-juan": [("Block Constructed", "http://web.archive.org/web/20130511034916/https://www.wizards.com/Magic/Magazine/Article.aspx?x=mtg/daily/eventcoverage/ptsj10/t8blockdecklists")],
}


def old_main(resolve, events):
    """Top 8 decks from the archived 1999-2007 pages, for placings (or team members) that have none yet."""
    total = 0
    jobs = {eid: [(fmt, u) for u in urls] for eid, (fmt, urls) in OLD.items()}
    for eid, pages in SWISS.items():
        jobs.setdefault(eid, []).extend(pages)
    for eid, pages in jobs.items():
        p = os.path.join(ROOT, "data", "decks", eid + ".json")
        rec, e = json.load(open(p)), events[eid]
        rec["decks"] = [d for d in rec["decks"] if d.get("source") != SOURCE]
        cutoff = (datetime.date.fromisoformat(e["date"]) + datetime.timedelta(days=3)).isoformat()
        people = {m: st for st in rec["standings"] for m in members(st["player"])}
        have = [(d["placing"], d["player"], kind(d.get("format"), d.get("limited"))) for d in rec["decks"]]
        added, unresolved, rejected = 0, set(), []
        for fmt, url in pages:
          lim = "draft" in fmt.lower()
          for who, main_, side_ in old_decks(get(url) or "", list(people)):
                st = people[who]
                if any(pl == st["place"] and same_player(who, pp) and same_kind(k, kind(fmt, lim)) for pl, pp, k in have):
                    continue
                n = sum(q for q, _ in main_)
                if lim and (n < 35 or n > 45) or not lim and n < 60:
                    rejected.append(f"{who} ({n})")  # misread page: never import a wrong list
                    continue
                if "two-headed" in fmt.lower():
                    side_ = []  # the listed extras are the team's shared unused cards
                lists = ([], [])
                for src, dst in ((main_, lists[0]), (side_, lists[1])):
                    for q, name in src:
                        name = re.sub(r"^RoP:\s*", "Rune of Protection: ", name)  # Sideboard Online shorthand
                        oid = resolve(name, cutoff)
                        if oid is None:
                            unresolved.add(name)
                        dst.append([q, oid, resolve.name(oid) if oid else name])
                deck = {"player": who, "placing": st["place"], "archetype": None, "format": fmt,
                        "title": f"{who}'s deck", "main": lists[0], "side": lists[1], "limited": lim,
                        "source_url": url, "source": SOURCE}
                deck["fidelity"] = fidelity(deck)
                rec["decks"].append(deck)
                have.append((st["place"], who, kind(fmt, lim)))
                added += 1
        rec["decks"].sort(key=lambda x: x["placing"])
        rec["unresolved"] = sorted(set(rec.get("unresolved", [])) | unresolved)
        rec["fuzzy"] = {**rec.get("fuzzy", {}), **resolve.fuzzy}
        resolve.fuzzy = {}
        with open(p, "w") as f:
            json.dump(rec, f, indent=1, ensure_ascii=False)
        total += added
        print(f"{eid:42} added={added} unresolved={sorted(unresolved)[:6]} rejected={rejected}", flush=True)
    return total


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
    total += old_main(resolve, events)
    print(f"added {total} decks from archived Wizards coverage")


if __name__ == "__main__":
    main()
