"""Build data/decks/<event_id>.json for events in a date range, from mtg.wiki.

Each file:
  {event_id, standings: [{place, player, archetype, refs}], decks: [...],
   unmatched_decks: [...], unresolved: [...], fuzzy: {raw: resolved}}
Each deck:
  {player, placing, archetype, format, title, main:[[qty, oracle_id, name]],
   side:[...], n_main, n_side, fidelity, limited, source_url}

Hand corrections go in data/aliases.json (card names) and
data/deck_overrides.json (whole decks / standings), never in the output.

Usage: python3 -I scripts/parse_decks.py [from_date] [to_date]
"""
import datetime, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
from wiki import raw, strip_links, page_url, ROOT
from resolve import Resolver, fix_rows

LIMITED_WORDS = ("draft", "sealed", "limited", "rochester")


def _load_aliases():
    p = os.path.join(ROOT, "data", "player_aliases.json")
    out = {}
    for canon, alts in (json.load(open(p)).items() if os.path.exists(p) else []):
        if canon.startswith("_"):
            continue
        group = [canon] + alts
        for n in group:
            out[n] = [g for g in group if g != n]
    return out


ALIASES = _load_aliases()


def fold(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]+", " ", s).strip()


# ---------- standings ----------

def _rows(tbl):
    head = tbl.split("\n|-", 1)[0]
    hdrs = [h.strip().lower() for h in re.findall(r"^!\s*(?:[^|\n]*\|)?([^\n]*)$", head, re.M)]
    rows = []
    for r in re.split(r"\n\|-[^\n]*", tbl)[1:]:
        r = re.sub(r"\n\|\}\s*$", "", r).strip()
        cells = re.split(r"\n[!|]\s?|\|\||!!", "\n" + r)
        attr = r'^\s*(?:align|style|rowspan|colspan)\s*=\s*"?[^|"]*"?\s*\|'
        cells = [re.sub(attr, "", re.sub(attr, "", c).strip().lstrip("|").strip()).strip()
                 for c in cells if c.strip() != ""]
        if len(cells) < 2:
            continue
        m = re.match(r"(\d+)", strip_links(cells[0]))
        if not m:
            continue
        rec = {"place": int(m.group(1))}
        # identify cells by content first (some source tables have swapped headers)
        for i, c in enumerate(cells[1:], 1):
            h = hdrs[i] if i < len(hdrs) else ""
            if "#" in c and "[[" in c and "refs" not in rec:
                rec["archetype"] = re.sub(r"\s*<br\s*/?>\s*", "; ", strip_links(c))
                rec["refs"] = [{"page": p.replace("_", " ").strip(), "anchor": a.replace("_", " ").strip(),
                                "label": strip_links(l)}
                               for p, a, l in re.findall(r"\[\[([^|\]#]*)#([^|\]]+)\|([^\]]*)\]\]", c)]
            elif re.search(r"\{\{flag", c, re.I) and "player" not in rec:
                rec["player"] = re.sub(r"\s*<br\s*/?>\s*", "; ", strip_links(c))
        for i, h in enumerate(hdrs[: len(cells)]):
            if ("player" in h or "team" in h) and "player" not in rec and "#" not in cells[i]:
                rec["player"] = re.sub(r"\s*<br\s*/?>\s*", "; ", strip_links(cells[i]))
            elif ("deck" in h or "archetype" in h) and "archetype" not in rec and not re.match(r"^[|$\d]", cells[i]) \
                    and not re.match(r"(?i)^(align|style)\s*=|^\$", strip_links(cells[i])):
                rec["archetype"] = strip_links(cells[i])
        if "player" in rec:
            rows.append(rec)
    return rows


def section_of(txt, sect):
    """Text of the section headed `sect` (series pages hold several events, one section each)."""
    m = re.search(r"^(=+)\s*" + re.escape(sect) + r"\s*=+\s*$", txt, re.M | re.I)
    if not m:
        return ""
    end = re.search(r"^={1,%d}[^=].*?=+\s*$" % len(m.group(1)), txt[m.end():], re.M)
    return txt[m.end(): m.end() + end.start() if end else None]


def templates(txt, names):
    """(start, body) of each {{name|...}} template in txt, case-insensitive, with nested {{...}} kept intact."""
    out = []
    for m in re.finditer(r"\{\{\s*(?:%s)\s*\|" % "|".join(names), txt, re.I):
        depth, i = 1, m.end()
        while i < len(txt) and depth:
            if txt.startswith("{{", i):
                depth += 1; i += 2
            elif txt.startswith("}}", i):
                depth -= 1; i += 2
            else:
                i += 1
        out.append((m.start(), txt[m.end(): i - 2]))
    return out


def params(body):
    """{name: value} of a template body, splitting only on top-level '|'."""
    parts, depth, cur, i = [], 0, "", 0
    while i < len(body):
        two = body[i:i + 2]
        if two in ("{{", "[["):
            depth += 1; cur += two; i += 2; continue
        if two in ("}}", "]]"):
            depth -= 1; cur += two; i += 2; continue
        if body[i] == "|" and depth == 0:
            parts.append(cur); cur = ""; i += 1; continue
        cur += body[i]; i += 1
    parts.append(cur)
    return {k.strip(): v.strip() for k, _, v in (p.partition("=") for p in parts) if _}


def parse_solo(txt, winner=None, cut=8):
    """Top 8 from a {{solo|p1=...|p1-e1=Deck}} template, as 2019+ pages list it under their "Top 8" heading.
    Prefers the block under a Top 8 / final heading; else the first block. Given the event's winner, only a block
    with that player first counts (series pages list several events' Top 8s)."""
    blocks = [(start, params(body)) for start, body in templates(txt, ["solo", "team"])]
    def heading(b):
        hs = re.findall(r"^==+\s*(.+?)\s*==+\s*$", txt[: b[0]], re.M)
        return (hs[-1] if hs else "").lower()
    clean = lambda v: strip_links(re.sub(r"<ref[^>]*/>|<ref[^>]*>.*?</ref>", "", re.sub(r"\{\{flag\|[^}]*\}\}", "", v, flags=re.I), flags=re.S)).strip()
    key = lambda n: re.sub(r"[^a-z]", "", fold(n.replace("ł", "l").replace("Ł", "L")).lower())
    first = lambda b: key(clean(b[1].get("p1") or b[1].get("p1-1") or ""))
    if winner:
        wins = {key(w) for w in winner.split(";") if w.strip()}
        blocks = [b for b in blocks if first(b) in wins or any(w and (w in first(b) or first(b) in w) for w in wins if first(b))]
    pick = next((b for b in blocks if re.search(r"top ?[48]|final|result", heading(b))), blocks[0] if blocks else None)
    if not pick:
        return []
    f = pick[1]
    # {{team}} lists members as p1-1, p1-2, ...: one "A; B; C" entry per placing, as team tables give it
    name = lambda n: clean(f.get(f"p{n}", "")) or "; ".join(x for x in (clean(f.get(f"p{n}-{m}", "")) for m in range(1, 7)) if x)
    rows = [{"place": n, "player": name(n), "archetype": clean(f.get(f"p{n}-e1", "")) or None}
            for n in range(1, cut + 1) if name(n)]
    if "extra1" in f and "deck" not in clean(f["extra1"]).lower():
        for r in rows:
            r["archetype"] = None  # e1 is a record column here, not the deck
    return rows if len(rows) >= min(4, cut) else []


def parse_standings(txt, sect=None, winner=None, cut=8):
    """Prefer the table under a 'Final result(s)'/'Final standings' heading; else a {{solo}} Top 8 template;
    else the last table that has Place + Player + Deck columns; else the last Place + Player table.
    (Without the template step, 2019+ pages fell back to their Day 1 standings table.)"""
    part = section_of(txt, sect) if sect else txt
    solo = parse_solo(part, winner, cut) if part else []  # a named section that isn't found must not borrow another event's Top 8
    txt = part or txt
    best, fallback = None, None
    for m in re.finditer(r"\{\|.*?\n\|\}", txt, re.S):
        tbl = m.group(0)
        head = tbl.split("\n|-", 1)[0].lower()
        if not (("place" in head or "rank" in head) and ("player" in head or "team" in head)):
            continue
        rows = [r for r in _rows(tbl) if r["place"] <= cut]
        if len(rows) < min(4, cut):
            continue
        before = txt[: m.start()]
        heads = re.findall(r"^==+\s*(.+?)\s*==+\s*$", before, re.M)
        last_h = (heads[-1] if heads else "").lower()
        h2 = [h for h in re.findall(r"^==\s*([^=].*?)\s*==\s*$", before, re.M)]
        sect = (h2[-1] if h2 else "").lower()
        if "final" in last_h or "final" in sect:
            if "junior" not in last_h:
                return rows
        if "deck" in head:
            best = rows
        fallback = rows
    return solo or best or fallback or []


# ---------- decklists ----------

def parse_block(body, resolve, before, unresolved):
    """main, side, and the sideboards kept apart when a shared main deck lists one per player
    ("Sideboard - Humpherys", "Sideboard - Kastle"): {surname heading: rows}."""
    main, side, named = [], [], {}
    cur = main
    for line in body.splitlines():
        line = strip_links(line).strip()
        if not line:
            continue
        if re.match(r"^sideboard", line, re.I):
            who = re.match(r"^sideboard\s*[-–]\s*([^\W\d][^\d()]*?)\s*$", line, re.I)
            cur = named.setdefault(who.group(1), []) if who else side
            continue
        m = re.match(r"^(\d+)\s*x?\s+(.+?)\s*$", line)
        if not m:
            continue  # section header or note
        qty, name = int(m.group(1)), re.sub(r"\s*\(.*?\)\s*$", "", m.group(2))
        oid = resolve(name, before)
        if oid is None:
            unresolved.add(name)
        cur.append([qty, oid, resolve.name(oid) if oid else name])
    if named and not side:
        side = [row for rows in named.values() for row in rows]
    return main, side, named


def decks_in(page_title, resolve, before, unresolved):
    txt = raw(page_title)
    out, heading = [], None
    for m in re.finditer(r"^(=+)\s*(.+?)\s*\1\s*$|<d([^>]*)>(.*?)</d>", txt, re.M | re.S):
        if m.group(1):
            heading = strip_links(m.group(2))
            continue
        t = re.search(r'title\s*=\s*"([^"]*)"', m.group(3))
        main, side, named = parse_block(m.group(4), resolve, before, unresolved)
        out.append({"page": page_title, "heading": heading, "title": t.group(1) if t else "",
                    "main": main, "side": side, "named_sides": named,
                    "source_url": page_url(page_title) + ("#" + heading.replace(" ", "_") if heading else "")})
    return out


def cfold(s):
    """fold without spaces, minus parentheticals and ', Champion'-style suffixes"""
    s = re.sub(r"\(.*?\)|,.*$", "", s or "")
    return fold(s).replace(" ", "")


def shared(d):
    return " and " in (d["heading"] or "")


KNOWN_KINDS = {"limited", "standard", "extended", "block", "modern", "pioneer", "legacy", "vintage", "historic",
               "explorer", "alchemy", "timeless"}


def kind(fmt, lim):
    """'limited', or a Constructed deck's format word ('Block constructed decks' -> 'block'): a Top 8 player can have
    one deck of each kind per event (the Swiss Constructed deck, the draft deck, ...)."""
    words = [w for w in (fmt or "").lower().split() if w not in ("team", "constructed", "decks", "deck")]
    return "limited" if lim else words[0] if words else ""


def same_kind(a, b):
    """Constructed decks whose format isn't named (a wiki 'Decks' page) could be any Constructed format."""
    if a == b:
        return True
    return "limited" not in (a, b) and (a not in KNOWN_KINDS or b not in KNOWN_KINDS)


def members(player):
    """The people in one standings entry: "A; B; C (Team name)" for a team, else just the player."""
    return [m for m in (re.sub(r"\s*\([^)]*\)\s*$", "", x).strip() for x in re.split(r";\s*", player)) if m]


def find(decks, used, page=None, anchor=None, player=None):
    pool = [(i, d) for i, d in enumerate(decks)
            if (i not in used or shared(d)) and (page is None or fold(d["page"]) == fold(page))]
    if anchor:
        a = cfold(anchor)
        for i, d in pool:
            if a and cfold(d["heading"]) == a:
                return i
        for i, d in pool:
            if a and (a in fold(d["heading"]).replace(" ", "") or a in fold(d["title"]).replace(" ", "")):
                return i
    if player:
        p = cfold(player)
        for i, d in pool:
            if p and (p in fold(d["heading"]).replace(" ", "") or p in fold(d["title"]).replace(" ", "")):
                return i
        sur = p.split()[-1] if p else ""
        for i, d in pool:
            if len(sur) > 3 and (sur in fold(d["heading"]).split() or sur in fold(d["title"]).split()):
                return i
    return None


def fidelity(d):
    nm, ns = sum(q for q, *_ in d["main"]), sum(q for q, *_ in d["side"])
    d["n_main"], d["n_side"] = nm, ns
    if any(oid is None for _, oid, _ in d["main"] + d["side"]):
        return "partial"
    if d["limited"]:
        return "complete" if nm >= 40 else "partial"
    if nm >= 60 and ns == 15:
        return "complete"
    if nm >= 60 and ns == 0:
        return "maindeck-only"
    return "partial"


def main():
    lo = sys.argv[1] if len(sys.argv) > 1 else "1996"
    hi = sys.argv[2] if len(sys.argv) > 2 else "2000"
    resolve = Resolver()
    events = [e for e in json.load(open(os.path.join(ROOT, "data", "events.json"))) if lo <= e["date"] < hi]
    ovp = os.path.join(ROOT, "data", "deck_overrides.json")
    overrides = json.load(open(ovp)) if os.path.exists(ovp) else {}
    os.makedirs(os.path.join(ROOT, "data", "decks"), exist_ok=True)
    os.makedirs(os.path.join(ROOT, "data", "review"), exist_ok=True)
    all_fuzzy, report = {}, []
    specs = json.load(open(os.path.join(ROOT, "data", "event_formats.json")))
    released = {c: v.get("released") for c, v in json.load(open(os.path.join(ROOT, "build", "sets.json"))).items()}
    for e in events:
        resolve.fuzzy = {}
        # Cards from an explicitly listed set are real even if the event ran before its official release
        # (PT Atlanta 1996 was played with Mirage). Push the anachronism cutoff past the newest such set.
        cutoff = max([e["date"]] + [released[c] for p in specs.get(e["id"], []) for c in (p.get("sets") or []) if released.get(c)])
        if cutoff > e["date"]:
            cutoff = (datetime.date.fromisoformat(cutoff) + datetime.timedelta(days=1)).isoformat()
        txt = raw(e["wiki"])
        subs = [s.strip() for s in re.findall(r"\|sub\d+\s*=\s*([^\n|]+)", txt[:400])] or ["Decks", "Top 8 decks"]
        subs = [s for s in subs if s not in ("Competitors", "Side events")]
        unresolved, decks = set(), []
        for s in subs:
            decks += decks_in(f"{e['wiki']}/{s}", resolve, cutoff, unresolved)
        ov = overrides.get(e["id"], {})
        standings = ov.get("standings") or parse_standings(txt, e["wiki"].partition("#")[2] or None, e.get("winner"), e.get("standings_cut", e.get("cut", 8)))
        used, out = set(), []
        for st in sorted(standings, key=lambda s: s["place"]):
            picks = []
            refs = st.get("refs") or []
            for r in refs:
                i = find(decks, used, r["page"] or None, r["anchor"])
                if i is None:
                    i = find(decks, used, r["page"] or None, player=st["player"])
                if i is not None and i not in [p[0] for p in picks]:
                    picks.append((i, r["label"], st["player"]))
            team = members(st["player"])
            if len(team) > 1 and not picks:  # a team placing: each member's own deck, under their own name
                for m in team:
                    i = find(decks, used | {p[0] for p in picks}, player=m)
                    if i is not None:
                        picks.append((i, st.get("archetype"), m))
            names = [st["player"]] + ALIASES.get(st["player"], [])
            for nm in names if not picks else []:
                i = find(decks, used, player=nm)
                if i is not None:
                    picks.append((i, st.get("archetype"), st["player"]))
                    break
            for i, label, who in picks:
                used.add(i)
                d = decks[i]
                fmt = d["page"].split("/", 1)[1] if "/" in d["page"] else ""
                lim = any(w in fmt.lower() for w in LIMITED_WORDS) or (
                    any(w in e["format_label"].lower() for w in LIMITED_WORDS) and "†" not in e["format_label"])
                side = d["side"]
                if d.get("named_sides"):  # one shared main deck, a sideboard per player: take this player's
                    sur = fold(who).split()[-1] if fold(who).split() else ""
                    mine = [rows for k, rows in d["named_sides"].items() if fold(k).split() and fold(k).split()[-1] == sur]
                    if len(mine) == 1:
                        side = mine[0]
                deck = {"player": who, "placing": st["place"], "archetype": label or st.get("archetype"),
                        "format": fmt, "title": d["title"], "main": fix_rows(e["id"], who, d["main"], resolve),
                        "side": fix_rows(e["id"], who, side, resolve),
                        "limited": lim, "source_url": d["source_url"]}
                if "day 1" in fmt.lower():
                    deck["note"] = "Listed on the source's Day 1 decks page; may not be the exact Top 8 deck."
                deck["fidelity"] = fidelity(deck)
                out.append(deck)
        rec = {"event_id": e["id"], "standings": standings, "decks": out,
               "unmatched_decks": [d["heading"] or d["title"] for i, d in enumerate(decks) if i not in used],
               "unresolved": sorted(unresolved), "fuzzy": dict(sorted(resolve.fuzzy.items()))}
        all_fuzzy.update({k: v for k, v in resolve.fuzzy.items()})
        with open(os.path.join(ROOT, "data", "decks", e["id"] + ".json"), "w") as f:
            json.dump(rec, f, indent=1, ensure_ascii=False)
        fid = {}
        for d in out:
            fid[d["fidelity"]] = fid.get(d["fidelity"], 0) + 1
        top8_with_deck = len({d["placing"] for d in out})
        report.append(f"{e['id']:28} top8={len(standings)} with_deck={top8_with_deck} decks={len(out)} "
                      f"{fid} unresolved={len(unresolved)} fuzzy={len(resolve.fuzzy)}")
    with open(os.path.join(ROOT, "data", "review", f"fuzzy_{lo}_{hi}.json"), "w") as f:
        json.dump(dict(sorted(all_fuzzy.items())), f, indent=1, ensure_ascii=False)
    print("\n".join(report))


if __name__ == "__main__":
    main()
