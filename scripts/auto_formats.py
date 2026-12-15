#!/usr/bin/env python3
"""Derive format specs for events that have no hand-curated entry in data/event_formats.json.

Reads each event's format label ("Standard†, Booster Draft") and writes parts marked "auto": true:
  constructed formats -> a type the legality engine knows by rule (standard, extended, modern, pioneer,
                         legacy, vintage, block)
  draft / sealed      -> the set named in the event ("Pro Tour March of the Machine"), else the newest
                         expansion or core set at the time, widened to its block
  Arena-only formats  -> type "arena": decks are kept, but no card pool is computed
The part marked † in the label is where the Top 8 was played; decks whose page names no format go there.
Hand-curated entries are never touched; re-running replaces only "auto" entries.
"""
import json, os, re, sys, unicodedata

sys.path.insert(0, os.path.dirname(__file__))
from legality import Legality, D

CONSTRUCTED = [  # (label words, type, deck-page match words)
    (("block constructed", "block"), "block", ["block"]),
    (("extended",), "extended", ["extended"]),
    (("standard", "type 2", "type ii"), "standard", ["standard"]),
    (("modern",), "modern", ["modern"]),
    (("pioneer",), "pioneer", ["pioneer"]),
    (("legacy",), "legacy", ["legacy"]),
    (("vintage",), "vintage", ["vintage"]),
    (("historic", "alchemy", "explorer", "timeless"), "arena", ["historic", "alchemy", "explorer", "timeless"]),
]
LIMITED = ("draft", "sealed", "rochester", "limited")


def fold(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9 ]+", " ", s).split()


def named_set(L, event_name, date):
    """'Pro Tour March of the Machine' -> 'mom' (the set the event was named after), if any."""
    tail = " ".join(w for w in fold(event_name) if w not in ("pro", "tour", "pt"))
    tail = re.sub(r"^\d{4} ", "", tail)
    if len(tail) < 4:
        return None
    best = None
    for code, v in L.setinfo.items():
        if v["type"] not in ("expansion", "core", "draft_innovation") or v.get("digital"):
            continue
        name = " ".join(fold(v["name"]))
        if name == tail or name.startswith(tail + " ") or (len(name) > 6 and tail.startswith(name)):
            if best is None or (name == tail) or v["released"] < L.setinfo[best]["released"]:
                best = code
    return best


NOT_IN_BOOSTERS = {"med"}  # Mythic Edition: sold on its own, never opened in draft boosters


def bonus_sheets(L, sets, date):
    """Bonus sheets opened in these sets' boosters (Kaladesh Inventions, Breaking News, The Big Score, Marvel
    Universe): masterpiece cards printed within three weeks of one of the sets' release. Some sheets run across
    several sets (Marvel Universe), so the window is applied to each card's printing date, not the sheet's.
    Returns [[sheet, from, to]]."""
    import datetime as dt
    out = []
    for s in sets:
        rel = L.setinfo.get(s, {}).get("released")
        if not rel:
            continue
        d = dt.date.fromisoformat(rel)
        lo, hi = (d - dt.timedelta(days=21)).isoformat(), min(date, (d + dt.timedelta(days=21)).isoformat())
        for c, v in L.setinfo.items():
            # masterpiece-type sheets, or a sheet Scryfall files as an expansion of the draft set (The Big Score)
            sheet = v["type"] == "masterpiece" or (v["type"] == "expansion" and v.get("parent") == s)
            if sheet and c not in NOT_IN_BOOSTERS and c not in sets and \
                    any(lo <= (r or "") <= hi for _, r in L.by_set.get(c, [])):
                out.append([c, lo, hi])
    return out


SPLIT = {k: v for k, v in json.load(open(D("data", "bonus_sheets.json"))).items() if not k.startswith("_")}


def limited_sets(L, e):
    """(sets, why, extra) where extra holds the bonus-sheet cards: {"bonus": [[sheet, from, to]], "bonus_cards":
    [names opened in a later set's boosters], "bonus_exclude": [those names, kept out of the earlier set's pool]}."""
    sets, why = _limited_sets(L, e)
    bonus = bonus_sheets(L, sets, e["date"])
    extra = {"bonus": bonus}
    later = [s for s in sets if s in SPLIT]
    if later:
        extra["bonus_cards"] = sorted({n for s in later for n in SPLIT[s]["cards"]})
        bonus += [[SPLIT[s]["sheet"], "", ""] for s in later if SPLIT[s]["sheet"] not in [b[0] for b in bonus]]
    excl = {n for s, v in SPLIT.items() if s not in sets and v["sheet"] in [b[0] for b in bonus] for n in v["cards"]}
    if excl:
        extra["bonus_exclude"] = sorted(excl)
    names = [L.setinfo[c]["name"] for c, _, _ in bonus]
    return sets, why + (f", with the {', '.join(names)} bonus sheet" if names else ""), extra


def _limited_sets(L, e):
    code = named_set(L, e["name"], e["date"])
    if code:
        return [code], f"named after {L.setinfo[code]['name']}"
    top = L.latest_set(e["date"], ("expansion",))  # PT drafts used the current block, not core sets
    if not top:
        return [], "no set found"
    blk = L.setinfo[top].get("block")
    if blk:
        sets = sorted((c for c, v in L.setinfo.items() if v.get("block") == blk and v["type"] == "expansion"
                       and v["released"] <= e["date"]), key=lambda c: L.setinfo[c]["released"])
        return sets, f"newest block at the time ({L.setinfo[top]['name']} block); verify against coverage"
    return [top], f"newest set at the time ({L.setinfo[top]['name']}); verify against coverage"


def parts_for(L, e):
    label = e["format_label"]
    chunks = [c.strip() for c in re.split(r",(?![^()]*\))|;", label) if c.strip()]
    parts = []
    for chunk in chunks:
        low = chunk.lower()
        top8 = "†" in chunk
        if low.startswith("team"):
            continue  # team portions: decks aren't individual Top 8 lists
        if any(w in low for w in LIMITED):
            sets, why, extra = limited_sets(L, e)
            parts.append({"label": chunk.replace("†", "").strip(), "type": "limited", "sets": sets, **extra,
                          "match": ["draft", "sealed", "limited"], "note": f"Auto: {why}.", "default": top8})
            continue
        for words, t, match in CONSTRUCTED:
            if any(w in low for w in words):
                note = "Played on MTG Arena: Arena-only cards and rebalanced versions are not modelled, so no card pool is computed." \
                    if t == "arena" or "arena" in low else None
                if "explorer" in low:
                    note = ("Explorer was Pioneer as playable on MTG Arena: Pioneer-legal cards available there, with no "
                            "digital-only or rebalanced cards and bans in place of rebalancing. It was retired in 2025 in "
                            "favour of Pioneer, which returns to top-level play in 2027. No card pool is computed.")
                parts.append({"label": chunk.replace("†", "").strip(), "type": t if not note else "arena",
                              "ban_format": t if t != "arena" else None, "match": match, "note": note, "default": top8})
                break
    # one Top 8 format: if nothing carries †, the first constructed part (else the only part) takes stray decks
    if parts and not any(p["default"] for p in parts):
        (next((p for p in parts if p["type"] != "limited"), parts[0]))["default"] = True
    for p in parts:
        p["auto"] = True
        if not p.get("note"):
            p.pop("note", None)
        if not p.get("ban_format"):
            p.pop("ban_format", None)
    return parts


def main():
    L = Legality()
    path = D("data", "event_formats.json")
    specs = json.load(open(path))
    events = json.load(open(D("data", "events.json")))
    made = 0
    for e in events:
        cur = specs.get(e["id"])
        if cur and not all(p.get("auto") for p in cur):
            continue  # hand-curated
        parts = parts_for(L, e)
        if parts:
            specs[e["id"]] = parts
            made += 1
    json.dump(specs, open(path, "w"), indent=1, ensure_ascii=False)
    print(f"auto format specs for {made} events")


if __name__ == "__main__":
    main()
