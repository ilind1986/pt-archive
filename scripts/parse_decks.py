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
from resolve import Resolver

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
        cells = [re.sub(r'^\s*(?:align|style|rowspan|colspan)\s*=\s*"?[^|"]*"?\s*\|', "", c).strip()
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
            elif ("deck" in h or "archetype" in h) and "archetype" not in rec and not re.match(r"^[|$\d]", cells[i]):
                rec["archetype"] = strip_links(cells[i])
        if "player" in rec:
            rows.append(rec)
    return rows


def parse_standings(txt):
    """Prefer the table under a 'Final result(s)'/'Final standings' heading; else the
    last table that has Place + Player + Deck columns; else the last Place + Player table."""
    best, fallback = None, None
    for m in re.finditer(r"\{\|.*?\n\|\}", txt, re.S):
        tbl = m.group(0)
        head = tbl.split("\n|-", 1)[0].lower()
        if not (("place" in head or "rank" in head) and ("player" in head or "team" in head)):
            continue
        rows = [r for r in _rows(tbl) if r["place"] <= 8]
        if len(rows) < 4:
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
    return best or fallback or []


# ---------- decklists ----------

def parse_block(body, resolve, before, unresolved):
    main, side = [], []
    cur = main
    for line in body.splitlines():
        line = strip_links(line).strip()
        if not line:
            continue
        if re.match(r"^sideboard", line, re.I):
            cur = side
            continue
        m = re.match(r"^(\d+)\s*x?\s+(.+?)\s*$", line)
        if not m:
            continue  # section header or note
        qty, name = int(m.group(1)), re.sub(r"\s*\(.*?\)\s*$", "", m.group(2))
        oid = resolve(name, before)
        if oid is None:
            unresolved.add(name)
        cur.append([qty, oid, resolve.name(oid) if oid else name])
    return main, side


def decks_in(page_title, resolve, before, unresolved):
    txt = raw(page_title)
    out, heading = [], None
    for m in re.finditer(r"^(=+)\s*(.+?)\s*\1\s*$|<d([^>]*)>(.*?)</d>", txt, re.M | re.S):
        if m.group(1):
            heading = strip_links(m.group(2))
            continue
        t = re.search(r'title\s*=\s*"([^"]*)"', m.group(3))
        main, side = parse_block(m.group(4), resolve, before, unresolved)
        out.append({"page": page_title, "heading": heading, "title": t.group(1) if t else "",
                    "main": main, "side": side,
                    "source_url": page_url(page_title) + ("#" + heading.replace(" ", "_") if heading else "")})
    return out


def cfold(s):
    """fold without spaces, minus parentheticals and ', Champion'-style suffixes"""
    s = re.sub(r"\(.*?\)|,.*$", "", s or "")
    return fold(s).replace(" ", "")


def shared(d):
    return " and " in (d["heading"] or "")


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
        standings = ov.get("standings") or parse_standings(txt)
        used, out = set(), []
        for st in sorted(standings, key=lambda s: s["place"]):
            picks = []
            refs = st.get("refs") or []
            for r in refs:
                i = find(decks, used, r["page"] or None, r["anchor"])
                if i is None:
                    i = find(decks, used, r["page"] or None, player=st["player"])
                if i is not None and i not in [p[0] for p in picks]:
                    picks.append((i, r["label"]))
            names = [st["player"]] + ALIASES.get(st["player"], [])
            for nm in names if not picks else []:
                i = find(decks, used, player=nm)
                if i is not None:
                    picks.append((i, st.get("archetype")))
                    break
            for i, label in picks:
                used.add(i)
                d = decks[i]
                fmt = d["page"].split("/", 1)[1] if "/" in d["page"] else ""
                lim = any(w in fmt.lower() for w in LIMITED_WORDS) or (
                    any(w in e["format_label"].lower() for w in LIMITED_WORDS) and "†" not in e["format_label"])
                deck = {"player": st["player"], "placing": st["place"], "archetype": label or st.get("archetype"),
                        "format": fmt, "title": d["title"], "main": d["main"], "side": d["side"],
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
