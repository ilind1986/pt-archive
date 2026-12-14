"""Build per-event legal card pools and validate every Top 8 deck against them.

Writes:
  build/pools/<event_id>.json   [{label, type, sets, legal:[oid], banned:[oid], restricted:[oid]}]
  build/validation.json         errors / warnings per event and deck
Exit code 1 if there are errors.

Usage: python3 -I scripts/build_pools.py [from_date] [to_date]
"""
import json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from legality import Legality, BASIC, D


def part_for(deck, parts):
    label = (deck.get("format") or "").lower()
    for p in parts:
        if any(w in label for w in p.get("match", [])):
            return p
    if len(parts) == 1:
        return parts[0]
    return next((p for p in parts if p.get("default")), None)


def main():
    lo = sys.argv[1] if len(sys.argv) > 1 else "1996"
    hi = sys.argv[2] if len(sys.argv) > 2 else "2000"
    L = Legality()
    specs = json.load(open(D("data", "event_formats.json")))
    events = [e for e in json.load(open(D("data", "events.json"))) if lo <= e["date"] < hi]
    os.makedirs(D("build", "pools"), exist_ok=True)
    kp = D("data", "known_issues.json")
    known = {(k["event"], k["player"], k["card"]) for k in (json.load(open(kp))["issues"] if os.path.exists(kp) else [])}
    report, n_err, n_warn = {}, 0, 0
    for e in events:
        errs, warns = [], []
        parts = specs.get(e["id"])
        dkp = D("data", "decks", e["id"] + ".json")
        if not parts or not os.path.exists(dkp):
            if not parts:
                warns.append({"check": "no format spec (team event or unrecognised format label)"})
            if not os.path.exists(dkp):
                warns.append({"check": "no Top 8 data parsed"})
            report[e["id"]] = {"errors": errs, "warnings": warns}
            n_warn += len(warns)
            continue
        auto = all(p.get("auto") for p in parts)
        pools = []
        for p in parts:
            pool = L.pool(p, e["date"]) if L.sets_for(p, e["date"]) else None
            p["_pool"] = pool
            if pool:
                pools.append({"label": p["label"], "type": p["type"], "sets": pool["sets"],
                              "legal": sorted(pool["legal"]), "banned": sorted(pool["banned"]),
                              "restricted": sorted(pool["restricted"])})
                if p.get("page_banned") is not None:
                    bn, _ = L.bans_at(L.ban_format(p, e["date"]), e["date"])
                    in_sets = lambda n: L.r(n) in pool["legal"]  # ignore bans on cards rotated out anyway
                    bn = {n for n in bn if in_sets(n)}
                    page = {n for n in p["page_banned"] if in_sets(n)}
                    if bn != page:
                        warns.append({"check": "ban list differs from event page", "part": p["label"],
                                      "computed_only": sorted(bn - page), "page_only": sorted(page - bn)})
        with open(D("build", "pools", e["id"] + ".json"), "w") as f:
            json.dump(pools, f, separators=(",", ":"))

        dk = json.load(open(dkp))
        if len(dk["standings"]) < 8 and e.get("kind") != "team":
            warns.append({"check": f"only {len(dk['standings'])} Top 8 placings parsed"})
        have = {d["placing"] for d in dk["decks"]}
        missing = [s["player"] for s in dk["standings"] if s["place"] not in have]
        if missing:
            warns.append({"check": "Top 8 players without a decklist", "players": missing})
        for d in dk["decks"]:
            who = f'{d["player"]} ({d["format"]})'
            p = part_for(d, parts)
            if p is None:
                warns.append({"check": "deck not mapped to a format part", "deck": who})
                continue
            pool = p["_pool"]
            if pool is None:
                continue
            cards = d["main"] + d["side"]
            counts = {}
            for q, oid, name in cards:
                if oid:
                    counts[oid] = counts.get(oid, 0) + q
            bad = sorted({L.cards[o]["name"] for o in counts if o not in pool["legal"]})
            ack = [c for c in bad if (e["id"], d["player"], c) in known]
            if ack:
                warns.append({"check": "known source issue (data/known_issues.json)", "deck": who, "cards": ack})
                bad = [c for c in bad if c not in ack]
            if bad:
                errs.append({"check": "card not legal in this format on this date", "deck": who, "cards": bad})
            if p["type"] != "limited":
                ban = sorted(L.cards[o]["name"] for o in counts if o in pool["banned"])
                if ban:
                    errs.append({"check": "banned card", "deck": who, "cards": ban})
                res = sorted(L.cards[o]["name"] for o in counts if o in pool["restricted"] and counts[o] > 1)
                if res:
                    errs.append({"check": "restricted card with >1 copy", "deck": who, "cards": res})
                over = sorted(L.cards[o]["name"] for o, q in counts.items()
                              if q > 4 and L.cards[o]["name"] not in BASIC and not L.cards[o]["type"].startswith("Basic")
                              and "any number of cards named" not in (L.cards[o]["text"] or ""))
                if over:
                    errs.append({"check": "more than 4 copies", "deck": who, "cards": over})
                if d["fidelity"] == "complete" and d["n_main"] < 60:
                    errs.append({"check": "complete deck under 60 cards", "deck": who})
        if auto and errs:  # auto-derived formats are approximate: problems go to review, not the build gate
            warns += [{**x, "check": "review (auto format): " + x["check"]} for x in errs]
            errs = []
        report[e["id"]] = {"errors": errs, "warnings": warns}
        n_err += len(errs)
        n_warn += len(warns)
    with open(D("build", "validation.json"), "w") as f:
        json.dump(report, f, indent=1, ensure_ascii=False)
    for eid, r in report.items():
        for x in r["errors"]:
            print("ERROR", eid, json.dumps(x, ensure_ascii=False))
    print(f"{len(events)} events, {n_err} errors, {n_warn} warnings -> build/validation.json")
    sys.exit(1 if n_err else 0)


if __name__ == "__main__":
    main()
