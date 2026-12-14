"""Build data/players.json from Top 8 standings, and tag each deck with an archetype family.

players.json: [{id, name, aliases, top8s: [{event_id, place}], wiki}]
Archetype family is a first-pass keyword guess (aggro / control / combo / tempo / midrange / prison),
stored as deck["family"] with deck["family_source"] = "keyword" until a human confirms it
in data/archetype_families.json ({"<event_id>|<player>": "control"}), which always wins.
"""
import glob, json, os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(__file__))
from wiki import ROOT

D = lambda *p: os.path.join(ROOT, *p)

FAMILY_WORDS = [
    ("combo", r"combo|pros.?bloom|bloom|corpse dance|recsur|nightmare|academy|high tide|prosperity|necro.?donate|trix|pandeburst|replenish|dream halls|enchantress|"
              r"cadaverous bloom|squandered|sneak attack|oath|stompy?\s*combo|forbidian|turbo|bargain|tinker"),
    ("prison", r"prison|tax|stasis|winter orb|armageddon\s*box|smokestack"),
    ("tempo", r"tempo|fish|draw-go|draw.go|faerie"),
    ("control", r"control|millstone|counter|tron|permission|wildfire|rack|deadguy\s*control|parfait|"
                r"tradewind|abeyance|necropotence|lauer|frenetic|monoblack"),
    ("aggro", r"sligh|black|cocoa|bugbind|weenie|jank|stompy|aggro|burn|red deck|deadguy|speed|zoo|beatdown|suicide|"
              r"goblins?|rebels?|elves|blue skies|rock|survival|reanimat|living death|sneak|ponza|white"),
    ("midrange", r"midrange|good stuff|five-color|rock|gro|ernham|erhnam|armageddon|geddon|haups"),
]


def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")


def family(arch):
    a = (arch or "").lower()
    for fam, rx in FAMILY_WORDS:
        if re.search(rx, a):
            return fam
    return None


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
    for f in sorted(glob.glob(D("data", "decks", "*.json"))):
        rec = json.load(open(f))
        eid = rec["event_id"]
        is_team = "team" in events[eid]["format_label"].lower() and "†" not in events[eid]["format_label"]
        for st in rec["standings"]:
            if is_team or st["player"].lower() == "unknown":
                continue
            for name in re.split(r";\s*", st["player"]):
                name = re.sub(r"\s*\(.*?\)", "", name).strip()
                if not name:
                    continue
                c = canon.get(name, name)
                p = players.setdefault(slug(c), {"id": slug(c), "name": c, "aliases": set(), "top8s": []})
                if name != c:
                    p["aliases"].add(name)
                p["top8s"].append({"event_id": eid, "place": st["place"]})
        changed = False
        for d in rec["decks"]:
            key = f'{eid}|{d["player"]}'
            if not d.get("archetype") and d.get("title"):  # fall back to the deck's own title
                t = re.sub(r"^.*?'s\s+|\s*deck\s*$|''", "", d["title"]).strip()
                d["archetype"] = t or None
            if d.get("archetype"):
                d["archetype"] = re.sub(r"\{\{([WUBRGC])\}\}", r"\1", d["archetype"])
            if d.get("limited"):
                d["family"], d["family_source"] = None, "limited"
            elif key in fam_over:
                d["family"], d["family_source"] = fam_over[key], "curated"
            else:
                d["family"], d["family_source"] = family(d.get("archetype")), "keyword"
            d["player_id"] = slug(canon.get(re.sub(r"\s*\(.*?\)", "", d["player"]).strip(), d["player"]))
            changed = True
        if changed:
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
