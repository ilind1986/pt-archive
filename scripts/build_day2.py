#!/usr/bin/env python3
"""Prepare Day 2 decklists (data/day2/*.json) for the site: build/day2/<event id>.json.

For each Day 2 deck:
  - top8: true when the same player's deck in the same format is already a Top 8 deck (the site shows that one)
  - player_id when the player is in players.json (a Top 8 player), so the name links to their page
  - archetype family, as build_players does for Top 8 decks (curated, else name, else nearest named decks);
    the reference set is every named Top 8 and Day 2 deck, always from other events
  - curve, colours and card-type counts, as build_stats does
and for each event the Day 2 metagame (archetypes and families over Top 8 + Day 2 decks) and most-played cards.

  python3 -I scripts/build_day2.py
"""
import glob, json, os, re, sys

sys.path.insert(0, os.path.dirname(__file__))
from wiki import ROOT
import archetype
from build_players import slug
from build_stats import deck_breakdown
from fetch_mtgtop8 import same_player
from resolve import Resolver, fix_rows

D = lambda *p: os.path.join(ROOT, *p)


def fmt_key(f):
    """'Standard decks', 'Standard' and 'standard' are one format; so are every way of writing a block format."""
    k = re.sub(r"[^a-z]", "", (f or "").lower())
    k = re.sub(r"(decks?|constructed)$", "", k)
    return "block" if "block" in k else k


def main_key(d):
    return sorted((oid, q) for q, oid, _ in d["main"] if oid)


def undouble(rows, cards):
    """A source that repeats a row (magic.gg's Strixhaven Championship Historic lists show Mizzix's Mastery as two
    4-ofs): when the same card appears twice with the same count and together they break the four-copy limit,
    keep one row. Basic lands and cards that allow any number (Relentless Rats and the like) are left alone."""
    out, seen = [], {}
    for r in rows:
        q, oid = r[0], r[1]
        c = cards.get(oid) or {}
        many = c.get("type", "").startswith("Basic") or "any number of cards named" in (c.get("text") or "")
        if oid and not many and (oid, q) in seen and q + seen[(oid, q)] > 4:
            continue
        seen[(oid, q)] = q
        out.append(r)
    return out


def main():
    cards = json.load(open(D("build", "cards.json")))
    resolver = Resolver()
    pids = {p["id"] for p in json.load(open(D("data", "players.json")))}
    alias_file = json.load(open(D("data", "player_aliases.json")))
    canon = {a: c for c, alts in alias_file.items() if not c.startswith("_") for a in alts}
    fam_path = D("data", "archetype_families.json")
    fam_over = json.load(open(fam_path)) if os.path.exists(fam_path) else {}
    top8 = {}
    for f in glob.glob(D("data", "decks", "*.json")):
        rec = json.load(open(f))
        top8[rec["event_id"]] = rec["decks"]
    recs = [json.load(open(f)) for f in sorted(glob.glob(D("data", "day2", "*.json")))]
    for rec in recs:
        for d in rec["decks"]:
            d["main"] = undouble(d["main"], cards)

    # reference decks for the composition vote: named Top 8 and Day 2 decks
    ref = []
    for eid, ds in top8.items():
        for d in ds:
            if not d.get("limited") and (fam := fam_over.get(f"{eid}|{d['player']}") or archetype.by_name(d.get("archetype"))):
                ref.append((eid, d.get("archetype"), fam, archetype.features(d["main"], cards)))
    for rec in recs:
        for d in rec["decks"]:
            if fam := archetype.by_name(d.get("archetype")):
                ref.append((rec["event_id"], d.get("archetype"), fam, archetype.features(d["main"], cards)))
    near = archetype.Neighbours(ref)

    os.makedirs(D("build", "day2"), exist_ok=True)
    for f in glob.glob(D("build", "day2", "*.json")):
        os.remove(f)
    total = dup = 0
    for rec in recs:
        eid = rec["event_id"]
        t8 = [d for d in top8.get(eid, []) if not d.get("limited")]
        out = []
        for d in rec["decks"]:
            d = dict(d)
            d["main"] = fix_rows(eid, d["player"], d["main"], resolver)
            d["side"] = fix_rows(eid, d["player"], d["side"], resolver)
            d["top8"] = any(same_player(x["player"], d["player"])
                            and (fmt_key(x["format"]) in (fmt_key(d["format"]), "") or main_key(x) == main_key(d)) for x in t8)
            pid = slug(canon.get(d["player"], d["player"]))
            d["player_id"] = pid if pid in pids else None
            d.update(archetype.classify(d, cards, eid, near, fam_over.get(f"{eid}|{d['player']}")))
            b = deck_breakdown({**d, "placing": d.get("place")}, cards)
            d.update({k: b[k] for k in ("curve", "colors", "lands", "creatures", "spells")})
            out.append(d)
            dup += d["top8"]
        # metagame over the whole Day 2 field: Top 8 decks plus the other Day 2 decks
        field = [{"archetype": x.get("archetype"), "family": x.get("family"), "main": x["main"]} for x in t8] + \
                [x for x in out if not x["top8"]]
        n = len(field)
        meta, fams, agg = {}, {}, {}
        for x in field:
            a = (x.get("archetype") or "Unknown").strip()
            meta.setdefault(a, {"archetype": a, "family": x.get("family"), "decks": 0})["decks"] += 1
            if x.get("family"):
                fams[x["family"]] = fams.get(x["family"], 0) + 1
            seen = set()
            for q, oid, name in x["main"]:
                if oid and not cards.get(oid, {}).get("type", "").startswith("Basic"):
                    c = agg.setdefault(oid, {"name": name, "oid": oid, "copies": 0, "decks": 0})
                    c["copies"] += q
                    if oid not in seen:
                        c["decks"] += 1
                        seen.add(oid)
        summary = {
            "metagame": sorted(({**m, "share": round(m["decks"] / n, 3)} for m in meta.values()), key=lambda m: -m["decks"]),
            "families": sorted(({"family": k, "decks": v, "share": round(v / n, 3)} for k, v in fams.items()), key=lambda x: -x["decks"]),
            "top_cards": sorted(({**c, "share": round(c["decks"] / n, 3), "avg": round(c["copies"] / c["decks"], 2)} for c in agg.values()),
                                key=lambda c: (-c["decks"], c["name"]))[:40],
            "field": n,
        }
        json.dump({"event_id": eid, "coverage": rec["coverage"], "decks": out, **summary},
                  open(D("build", "day2", eid + ".json"), "w"), ensure_ascii=False)
        total += len(out)
    fam_n = sum(1 for r in glob.glob(D("build", "day2", "*.json")))
    print(f"Day 2: {fam_n} events, {total} decks ({dup} are also Top 8 decks)")


if __name__ == "__main__":
    main()
