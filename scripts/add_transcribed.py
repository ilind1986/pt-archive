#!/usr/bin/env python3
"""Add hand-transcribed decklists (data/transcribed_decks.json) to their events' deck files.

For sources that publish lists only as images (magic.gg's 2019 World Championship draft decks). Each deck is matched
to a Top 8 standing by player name, its cards resolved against Scryfall as of a few days after the event, and it is
added unless that player already has a deck of the same kind there. Re-runs replace this script's own output.
"""
import datetime, json, os, sys
sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT
from parse_decks import fidelity, same_kind, kind
from fetch_mtgtop8 import same_player


def main():
    data = {k: v for k, v in json.load(open(os.path.join(ROOT, "data", "transcribed_decks.json"))).items()
            if not k.startswith("_")}
    events = {e["id"]: e for e in json.load(open(os.path.join(ROOT, "data", "events.json")))}
    resolve, total = Resolver(), 0
    for eid, spec in data.items():
        p = os.path.join(ROOT, "data", "decks", eid + ".json")
        if eid not in events or not os.path.exists(p):
            print(f"{eid}: skipped, no event or deck file")
            continue
        e, rec = events[eid], json.load(open(p))
        rec["decks"] = [d for d in rec["decks"] if d.get("source") != "transcribed"]
        cutoff = (datetime.date.fromisoformat(e["date"]) + datetime.timedelta(days=3)).isoformat()
        added, unresolved = 0, set()
        for t in spec["decks"]:
            st = next((s for s in rec["standings"] if same_player(t["player"], s["player"])), None)
            if not st:
                print(f"{eid}: {t['player']} is not in the Top {e.get('cut', 8)}")
                continue
            lim = any(w in t["format"].lower() for w in ("draft", "sealed"))
            if any(d["placing"] == st["place"] and same_kind(kind(d["format"], d["limited"]), kind(t["format"], lim))
                   for d in rec["decks"]):
                continue
            main_, side_ = [], []
            for src, dst in ((t["main"], main_), (t.get("side", []), side_)):
                for q, name in src:
                    oid = resolve(name, cutoff)
                    if oid is None:
                        unresolved.add(name)
                    dst.append([q, oid, resolve.name(oid) if oid else name])
            deck = {"player": st["player"], "placing": st["place"], "archetype": None, "format": t["format"],
                    "title": f"{e['name']}: {t['player']}", "main": main_, "side": side_, "limited": lim,
                    "source_url": spec["source_url"], "source": "transcribed", "note": spec.get("note")}
            deck["fidelity"] = fidelity(deck)
            rec["decks"].append(deck)
            added += 1
        rec["decks"].sort(key=lambda x: x["placing"])
        rec["unresolved"] = sorted(set(rec.get("unresolved", [])) | unresolved)
        json.dump(rec, open(p, "w"), indent=1, ensure_ascii=False)
        total += added
        print(f"{eid}: added {added}, unresolved {sorted(unresolved)}")
    print("added", total, "transcribed decks")


if __name__ == "__main__":
    main()
