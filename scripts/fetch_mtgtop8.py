#!/usr/bin/env python3
"""Fill Top 8 decklists that MTG Wiki doesn't carry (most events after 2000) from MTGTop8.

For each event with Top 8 players lacking a deck:
  1. search MTGTop8 for professional-level decks dated within the event's window
  2. match each result's player to the wiki standings (accents, aliases, small spelling differences)
  3. download that deck's plain-text export and resolve card names like parse_decks does
Never replaces a deck that came from the wiki. Every deck links to its MTGTop8 page.

Politeness: MTGTop8's robots.txt asks for a 5 s crawl delay; requests are spaced 5 s apart, sent with a
generic user agent, and cached in cache/mtgtop8/ so re-runs (and --offline) make no requests.

  python3 -I scripts/fetch_mtgtop8.py [--offline] [from_year] [to_year]
"""
import datetime, difflib, hashlib, html, json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import ALIASES, fidelity, fold, members, kind, same_kind

BASE = "https://mtgtop8.com/"
UA = "SpikeWeaver/0.1 (fan-made Pro Tour history archive)"
CACHE = os.path.join(ROOT, "cache", "mtgtop8")
DELAY = 5.0
OFFLINE = "--offline" in sys.argv
_last = [0.0]


def get(path):
    url = BASE + path
    f = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest() + ".html")
    if os.path.exists(f):
        return open(f, encoding="utf-8", errors="replace").read()
    if OFFLINE:
        return None
    wait = DELAY - (time.time() - _last[0])
    if wait > 0:
        time.sleep(wait)
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    for attempt in range(3):
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                body = r.read().decode("utf-8", errors="replace")
            break
        except Exception as ex:  # transient network trouble: back off, then give up on this URL
            _last[0] = time.time()
            if attempt == 2:
                print("  fetch failed:", url, ex)
                return None
            time.sleep(DELAY * (attempt + 2))
    _last[0] = time.time()
    os.makedirs(CACHE, exist_ok=True)
    with open(f, "w", encoding="utf-8") as fh:
        fh.write(body)
    return body


def text(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def search(date, event=None, pages=8):
    """All professional-level decks MTGTop8 lists within a few days of an event's start date
    (only those of one event, by MTGTop8's event title, when given: big events run past the usual page limit)."""
    d = datetime.date.fromisoformat(date)
    q = {"compet_check[P]": "1", "date_start": (d - datetime.timedelta(days=2)).strftime("%d/%m/%y"),
         "date_end": (d + datetime.timedelta(days=6)).strftime("%d/%m/%y")}
    if event:
        q["event_titre"] = event
    rows, seen = [], set()
    for page in range(1, pages + 1):
        body = get("search?" + urllib.parse.urlencode({**q, "current_page": page}))
        if not body:
            break
        new = 0
        for tr in re.findall(r"<tr class=hover_tr>(.*?)</tr>", body, re.S):
            tds = re.findall(r"<td[^>]*>(.*?)</td>", tr, re.S)
            m = re.search(r"event\?e=(\d+)&d=(\d+)&f=(\w+)", tr)
            if not m or len(tds) < 8 or m.group(2) in seen:
                continue
            seen.add(m.group(2))
            new += 1
            rows.append({"e": m.group(1), "d": m.group(2), "f": m.group(3), "deck": text(tds[1]), "player": text(tds[2]),
                         "format": text(tds[3]), "event": text(tds[4]), "rank": text(tds[6])})
        if new == 0:
            break
    return rows


# Events MTGTop8 dates differently from us, so the date search misses them: their MTGTop8 event ids
# (found by checking each event's Top 8 against mtg.wiki and Wizards' coverage).
EVENT_IDS = {
    "1999-pt-washington-d-c": ["9191"], "2000-los-angeles": ["9193"], "2000-pt-new-york-team": ["9197"],
    "2001-pt-new-york": ["9199"], "2002-pt-boston": ["9205"], "2003-pt-boston": ["9209"], "2004-pt-kobe": ["9211"],
    "2004-pt-seattle": ["9213"], "2005-pt-atlanta": ["9215"], "2006-pt-charleston": ["9221"],
    "2007-pt-san-diego": ["9225"], "2007-pt-valencia": ["57"],
    "2012-players-championship": ["3138"], "2014-world-championship": ["8670", "8671"],
    "2024-world-championship": ["60938"],
}
# MTGTop8 transcription errors, checked against the original coverage. 1999 D.C. (Urza block): Wizards' finals decks
# list "RoP: Black" / "RoP: White" (Rune of Protection); MTGTop8 has Circle of Protection, which wasn't in the block.
CORRECTIONS = {"1999-pt-washington-d-c": [(r"^Circle of Protection: ", "Rune of Protection: ")]}
FORMATS = {"LI": "Limited", "EX": "Extended", "BL": "Block", "ST": "Standard", "MO": "Modern", "LE": "Legacy",
           "VI": "Vintage", "T1": "Vintage", "PI": "Pioneer", "PAU": "Pauper"}


def event_rows(eid, name):
    """Every deck on one MTGTop8 event page, in the shape search() returns."""
    body = get(f"event?e={eid}") or ""
    rows = []
    for block in re.split(r'<div style="display:flex;align-items:center;">', body)[1:]:
        m = re.search(r"href=\?e=%s&d=(\d+)&f=(\w+)>([^<]+)</a>" % eid, block)
        pl = re.search(r"class=player href=search\?player=([^>\s]+)>", block)
        rk = re.search(r"class=S14>([^<]+)</div>", block)
        if m and pl:
            rows.append({"e": eid, "d": m.group(1), "f": m.group(2), "deck": html.unescape(m.group(3)).strip(),
                         "player": urllib.parse.unquote_plus(pl.group(1), encoding="latin-1"),
                         "format": FORMATS.get(m.group(2), m.group(2)), "event": name,
                         "rank": rk.group(1).strip() if rk else ""})
    return list({r["d"]: r for r in rows}.values())


def deck_text(row):
    body = get(f"mtgo?d={row['d']}")
    if not body or "<html" in body[:200].lower():
        return None
    main, side, cur = [], [], None
    cur = main
    for line in body.splitlines():
        line = line.strip()
        if not line:
            continue
        if line.lower().startswith("sideboard"):
            cur = side
            continue
        m = re.match(r"^(\d+)\s+(.+)$", line)
        if m:
            cur.append((int(m.group(1)), m.group(2).strip()))
    return main, side


STOP = {"pro", "tour", "players", "player", "the", "of", "championship", "championships", "pt", "series", "and",
        "magic", "mtg", "event", "decks", "anniversary"}
ROMAN = {"i", "ii", "iii", "iv", "v", "vi", "vii", "viii", "ix", "x"}


def _toks(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"\bseries \d+\b|\b(19|20)\d\d\b|\btop 8\b", " ", s)  # season labels, years, "Top 8" don't tell events apart
    return [("world" if t == "worlds" else t) for t in re.findall(r"[a-z0-9]+", s)]


def same_event(e, cand):
    """Is the MTGTop8 event named `cand` the archive event `e`? It must share a distinctive word with the name (or name
    the city), and any event number must agree: MC VI is not MC VII, Players Tour Online 1 is not Online 2.
    Without this, every pro-level deck in the date window counted, so a player in two nearby events could get the
    other event's deck."""
    if "magic cup" in cand.lower() and "magic cup" not in e["name"].lower():
        return False  # the World Magic Cup shared Worlds' venue and dates in 2013-14
    nums = lambda t: {x for x in t if x in ROMAN or re.fullmatch(r"\d+(st|nd|rd|th)?", x)}
    a, c = _toks(e["name"]), _toks(cand.split("@")[0])
    if nums(a) != nums(c):
        return False
    sig = {x for x in a if x not in STOP and x not in ROMAN and not x.isdigit()}
    city = {x for x in _toks(e.get("location") or "") if x not in STOP}
    return bool(sig & set(c)) or bool(city & set(_toks(cand)))


def same_player(a, b):
    fa, fb = fold(a), fold(b)
    if not fa or not fb:
        return False
    if fa == fb or fa.replace(" ", "") == fb.replace(" ", ""):
        return True
    ta, tb = fa.split(), fb.split()
    # family name first or last ("Lee Shi Tian" / "Shi Tian Lee"), or the fuller form of a name ("Ernest Lim Pei Jin")
    if sorted(ta) == sorted(tb):
        return True
    short, long_ = sorted((ta, tb), key=len)
    if len(short) >= 2 and long_[: len(short)] == short:
        return True
    # same surname and first initial ("Kenji Tsumura" / "K. Tsumura"), or a close spelling of the full name
    if ta[-1] == tb[-1] and ta[0][0] == tb[0][0]:
        return True
    return difflib.SequenceMatcher(None, fa, fb).ratio() >= 0.88


def main():
    years = [a for a in sys.argv[1:] if a.isdigit()]
    lo, hi = (years + ["2000", "2028"])[:2]
    resolve = Resolver()
    events = [e for e in json.load(open(os.path.join(ROOT, "data", "events.json"))) if lo <= e["date"] < hi]
    sets = json.load(open(os.path.join(ROOT, "build", "sets.json")))
    specs = json.load(open(os.path.join(ROOT, "data", "event_formats.json")))
    total, report = 0, []
    for e in events:
        p = os.path.join(ROOT, "data", "decks", e["id"] + ".json")
        if not os.path.exists(p):
            continue
        rec = json.load(open(p))
        have = {d["placing"] for d in rec["decks"]}
        def missing(st):  # a team placing still needs every member without a deck there
            team = members(st["player"])
            if len(team) < 2:
                return [] if st["place"] in have else [st["player"]]
            got = [d["player"] for d in rec["decks"] if d["placing"] == st["place"]]
            return [m for m in team if not any(same_player(m, g) for g in got)]
        # mixed-format events: Top 8 players also played other formats in the Swiss; look for those decks too
        mixed = len(specs.get(e["id"], [])) > 1
        need = [s for s in rec["standings"] if missing(s) or mixed]
        if not need:
            continue
        rows = ([r for x in EVENT_IDS[e["id"]] for r in event_rows(x, e["name"])] if e["id"] in EVENT_IDS
                else [r for r in search(e["date"]) if same_event(e, r["event"])])
        cutoff = max([e["date"]] + [sets[c]["released"] for q in specs.get(e["id"], []) for c in (q.get("sets") or [])
                                    if sets.get(c, {}).get("released")])
        cutoff = (datetime.date.fromisoformat(cutoff) + datetime.timedelta(days=1)).isoformat()
        added, unresolved = 0, set()
        for st in need:
            names = (missing(st) or members(st["player"])) + ALIASES.get(st["player"], [])
            kinds = [(d["player"], kind(d.get("format"), d.get("limited"))) for d in rec["decks"] if d["placing"] == st["place"]]
            mine = [r for r in rows if any(same_player(n, r["player"]) for n in names)]
            for r in mine:
                member = next(n for n in names if same_player(n, r["player"]))
                lim_r = r["format"].lower() in ("limited", "draft", "sealed")
                if any(same_player(member, pp) and same_kind(k, kind(r["format"], lim_r)) for pp, k in kinds):
                    continue  # this player already has a deck of this format here
                parsed = deck_text(r)
                if not parsed:
                    continue
                main_, side_ = [], []
                for src, dst in ((parsed[0], main_), (parsed[1], side_)):
                    for q, name in src:
                        for pat, to in CORRECTIONS.get(e["id"], []):
                            name = re.sub(pat, to, name)
                        oid = resolve(name, cutoff)
                        if oid is None:
                            unresolved.add(name)
                        dst.append([q, oid, resolve.name(oid) if oid else name])
                lim = r["format"].lower() in ("limited", "draft", "sealed")
                deck = {"player": member, "placing": st["place"],
                        "archetype": None if lim else r["deck"], "format": r["format"],
                        "title": f'{r["event"]}: {r["deck"]}', "main": main_, "side": side_, "limited": lim,
                        "source_url": f'{BASE}event?e={r["e"]}&d={r["d"]}&f={r["f"]}', "source": "MTGTop8"}
                deck["fidelity"] = fidelity(deck)
                rec["decks"].append(deck)
                kinds.append((member, kind(r["format"], lim)))
                added += 1
        if added:
            rec["decks"].sort(key=lambda d: d["placing"])
            rec["unresolved"] = sorted(set(rec.get("unresolved", [])) | unresolved)
            rec["fuzzy"] = {**rec.get("fuzzy", {}), **resolve.fuzzy}
            resolve.fuzzy = {}
            with open(p, "w") as f:
                json.dump(rec, f, indent=1, ensure_ascii=False)
        total += added
        events_seen = sorted({r["event"] for r in rows})
        report.append(f"{e['id']:40} need={len(need)} found_rows={len(rows)} added={added} unresolved={len(unresolved)} "
                      f"mtgtop8={events_seen[:3]}")
        print(report[-1], flush=True)
    print(f"added {total} decks from MTGTop8")


if __name__ == "__main__":
    main()
