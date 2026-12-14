"""Per-event Top 8 breakdowns, modelled on MTGGoldfish's tournament pages.

build/stats/<event_id>.json:
  metagame:  [{archetype, family, decks, share}]            (Top 8 constructed decks)
  families:  [{family, decks, share}]
  top_cards: {all|creatures|spells|lands: [{name, oid, copies, decks, share, avg}]}  (maindeck)
  decks:     [{player, placing, archetype, by_type: {Creature: [[qty, name]], ...},
               curve: {"0": n, ..., "7+": n}, colors: {W: n, ...}, lands, creatures, spells}]
Limited events get the per-deck breakdown only.
"""
import glob, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from wiki import ROOT

D = lambda *p: os.path.join(ROOT, *p)
TYPE_ORDER = ["Creature", "Planeswalker", "Instant", "Sorcery", "Artifact", "Enchantment", "Land", "Other"]


def primary_type(t):
    front = t.split(" // ")[0]
    for k in TYPE_ORDER[:-1]:
        if k in front:
            return "Creature" if "Creature" in front else ("Land" if "Land" in front else k)
    return "Other"


def deck_breakdown(d, cards):
    by_type, curve, colors = {}, {}, {}
    for q, oid, name in d["main"]:
        c = cards.get(oid) if oid else None
        t = primary_type(c["type"]) if c else "Other"
        by_type.setdefault(t, []).append([q, name])
        if c and t != "Land":
            k = str(int(c["cmc"])) if c["cmc"] < 7 else "7+"
            curve[k] = curve.get(k, 0) + q
            for col in c["colors"]:
                colors[col] = colors.get(col, 0) + q
    count = lambda t: sum(q for q, _ in by_type.get(t, []))
    return {"player": d["player"], "player_id": d.get("player_id"), "placing": d["placing"],
            "archetype": d.get("archetype"), "family": d.get("family"), "format": d["format"],
            "by_type": {t: by_type[t] for t in TYPE_ORDER if t in by_type},
            "curve": dict(sorted(curve.items())), "colors": colors,
            "lands": count("Land"), "creatures": count("Creature"),
            "spells": sum(count(t) for t in TYPE_ORDER if t not in ("Land", "Creature"))}


def main():
    cards = json.load(open(D("build", "cards.json")))
    os.makedirs(D("build", "stats"), exist_ok=True)
    for f in sorted(glob.glob(D("data", "decks", "*.json"))):
        rec = json.load(open(f))
        decks = rec["decks"]
        out = {"event_id": rec["event_id"], "decks": [deck_breakdown(d, cards) for d in decks]}
        con = [d for d in decks if not d["limited"]]
        if con:
            n = len(con)
            meta, fams = {}, {}
            for d in con:
                a = d.get("archetype") or "Unknown"
                meta.setdefault(a, {"archetype": a, "family": d.get("family"), "decks": 0})["decks"] += 1
                fk = d.get("family") or "unclassified"
                fams[fk] = fams.get(fk, 0) + 1
            out["metagame"] = sorted(({**m, "share": round(m["decks"] / n, 3)} for m in meta.values()),
                                     key=lambda m: -m["decks"])
            out["families"] = sorted(({"family": k, "decks": v, "share": round(v / n, 3)} for k, v in fams.items()),
                                     key=lambda x: -x["decks"])
            agg = {}
            for d in con:
                seen = set()
                for q, oid, name in d["main"]:
                    if not oid:
                        continue
                    a = agg.setdefault(oid, {"name": name, "oid": oid, "copies": 0, "decks": 0})
                    a["copies"] += q
                    if oid not in seen:
                        a["decks"] += 1
                        seen.add(oid)
            rows = [{**a, "share": round(a["decks"] / n, 3), "avg": round(a["copies"] / a["decks"], 2)} for a in agg.values()]
            rows.sort(key=lambda r: (-r["copies"], r["name"]))
            basic = lambda r: cards[r["oid"]]["type"].startswith("Basic")
            kind = lambda r: primary_type(cards[r["oid"]]["type"])
            out["top_cards"] = {
                "all": [r for r in rows if not basic(r)][:25],
                "creatures": [r for r in rows if kind(r) == "Creature"][:15],
                "spells": [r for r in rows if kind(r) not in ("Creature", "Land")][:15],
                "lands": [r for r in rows if kind(r) == "Land" and not basic(r)][:10]}
        json.dump(out, open(D("build", "stats", rec["event_id"] + ".json"), "w"), indent=1, ensure_ascii=False)
    print("stats for", len(glob.glob(D("build", "stats", "*.json"))), "events")


if __name__ == "__main__":
    main()
