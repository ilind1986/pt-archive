"""Build data/players.json from Top 8 standings, and tag each deck with an archetype family.

players.json: [{id, name, aliases, top8s: [{event_id, place}], wiki}]
Archetype family is a first-pass keyword guess (aggro / control / combo / tempo / midrange / prison),
stored as deck["family"] with deck["family_source"] = "keyword" until a human confirms it
in data/archetype_families.json ({"<event_id>|<player>": "control"}), which always wins.
"""
import glob, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
from wiki import ROOT
import archetype

D = lambda *p: os.path.join(ROOT, *p)

def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def main():
    alias_file = json.load(open(D("data", "player_aliases.json")))
    canon = {}
    for c, alts in alias_file.items():
        if c.startswith("_"):
            continue
        canon[c] = c
        for a in alts:
            canon[a] = c
    fam_path = D("data", "archetype_families.json")
    fam_over = json.load(open(fam_path)) if os.path.exists(fam_path) else {}
    events = {e["id"]: e for e in json.load(open(D("data", "events.json")))}
    players = {}
    pending, recs = [], []  # constructed decks to classify once every event is read; files to write back
    for f in sorted(glob.glob(D("data", "decks", "*.json"))):
        rec = json.load(open(f))
        eid = rec["event_id"]
        is_team = "team" in events[eid]["format_label"].lower() and "†" not in events[eid]["format_label"]
        for st in rec["standings"]:
            if st["player"].lower() == "unknown":
                continue
            if is_team and ";" not in st["player"]:
                continue  # a team listed by its name alone ("Chicken Ranch"): no players to credit
            team = re.search(r"\(([^()]*)\)\s*$", st["player"])
            for name in re.split(r";\s*", st["player"]):
                name = re.sub(r"\s*\(.*?\)", "", name).strip()
                if not name:
                    continue
                c = canon.get(name, name)
                p = players.setdefault(slug(c), {"id": slug(c), "name": c, "aliases": set(), "top8s": []})
                if name != c:
                    p["aliases"].add(name)
                p["top8s"].append({"event_id": eid, "place": st["place"],
                                   **({"team": team.group(1) if team else True} if is_team else {})})
        changed = False
        for d in rec["decks"]:
            key = f'{eid}|{d["player"]}'
            if not d.get("archetype") and d.get("title"):  # fall back to the deck's own title
                t = re.sub(r"^.*?'s\s+|\s*deck\s*$|''", "", d["title"]).strip()
                d["archetype"] = t or None
            if d.get("archetype"):
                d["archetype"] = re.sub(r"\{\{([WUBRGC])\}\}", r"\1", d["archetype"])
            for k in ("family", "family_source", "family_conf", "family_like"):
                d.pop(k, None)
            if d.get("limited"):
                d["family"], d["family_source"] = None, "limited"
            else:
                pending.append((eid, d, fam_over.get(key)))
            d["player_id"] = slug(canon.get(re.sub(r"\s*\(.*?\)", "", d["player"]).strip(), d["player"]))
            changed = True
        if changed:
            recs.append((f, rec))
    # archetype families: curated, else the deck's name, else its nearest named decks by composition
    cards = json.load(open(D("build", "cards.json")))
    feats = {id(d): archetype.features(d["main"], cards) for _, d, _ in pending}
    ref = [(eid, d.get("archetype"), cur or archetype.by_name(d.get("archetype")), feats[id(d)]) for eid, d, cur in pending]
    near = archetype.Neighbours(ref)
    for eid, d, cur in pending:
        d.update(archetype.classify(d, cards, eid, near, cur))
    for f, rec in recs:
        json.dump(rec, open(f, "w"), indent=1, ensure_ascii=False)
    out = sorted(({**p, "aliases": sorted(p["aliases"])} for p in players.values()),
                 key=lambda p: (-len(p["top8s"]), p["name"]))
    json.dump(out, open(D("data", "players.json"), "w"), indent=1, ensure_ascii=False)
    print(len(out), "players. Most Top 8s 1996-99:",
          ", ".join(f'{p["name"]} ({len(p["top8s"])})' for p in out[:6]))
    fams = {}
    for f in glob.glob(D("data", "decks", "*.json")):
        for d in json.load(open(f))["decks"]:
            fams[d["family"]] = fams.get(d["family"], 0) + 1
    print("families:", fams)


if __name__ == "__main__":
    main()
