"""Parse {{Top 8 Playoff}} / {{8TeamBracket}}-style templates into data/brackets.json.

[{event_id, matches: [{round: "QF"|"SF"|"F", a, b, score_a, score_b, winner}]}]
Player names are canonicalised with data/player_aliases.json and carry a player_id,
so analyses can join each side to its deck (data/decks/<event>.json -> decks[].player_id).
"""
import difflib, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from wiki import raw, strip_links, ROOT
from build_players import slug

D = lambda *p: os.path.join(ROOT, *p)
ROUND = {1: "QF", 2: "SF", 3: "F"}


def main(lo="1996", hi="2000"):
    alias_file = json.load(open(D("data", "player_aliases.json")))
    canon = {a: c for c, alts in alias_file.items() if not c.startswith("_") for a in alts + [c]}
    out = []
    for e in json.load(open(D("data", "events.json"))):
        if not (lo <= e["date"] < hi):
            continue
        txt = raw(e["wiki"])
        m = re.search(r"\{\{\s*(?:Top 8 Playoff|8TeamBracket)[^\n]*\n(.*?)\n\}\}", txt, re.S)
        if not m:
            continue
        top8 = [st["player"] for st in json.load(open(D("data", "decks", e["id"] + ".json")))["standings"]]
        ids = {slug(canon.get(t, t)): canon.get(t, t) for t in top8}

        def resolve(raw_name):
            """Map a bracket name to the event's own Top 8 name (surname only, 'Last, First', short forms, typos)."""
            n = strip_links(raw_name).strip()
            if "," in n and not n.endswith("Jr."):
                n = " ".join(reversed([x.strip() for x in n.split(",", 1)]))
            n = canon.get(n, n)
            sn = slug(n)
            if sn in ids:
                return ids[sn]
            first, last = sn.split("-")[0], sn.split("-")[-1]
            hits = [v for k, v in ids.items() if k.split("-")[-1] == last]
            if len(hits) != 1:  # e.g. "Steven OMS", "Gab Tsang": same first-name prefix
                hits = [v for k, v in ids.items() if k.startswith(first[:3]) and (last[:1] in k.split("-")[-1][:1] or last == first)]
            if len(hits) == 1:
                return hits[0]
            close = difflib.get_close_matches(sn, list(ids), n=1, cutoff=0.6)
            return ids[close[0]] if close else n

        # flags, citations and piped links carry their own "|": drop them before splitting fields
        block = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", m.group(1), flags=re.S)
        block = re.sub(r"\{\{flag\|[^}]*\}\}", "", block, flags=re.I)
        block = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", block)
        fields = dict(re.findall(r"\|\s*(RD\d-(?:team|score)\d+)\s*=\s*([^\n|]*)", block))
        matches = []
        for rd in (1, 2, 3):
            n = 1
            while f"RD{rd}-team{n:02d}" in fields:
                ta, tb = fields.get(f"RD{rd}-team{n:02d}", ""), fields.get(f"RD{rd}-team{n + 1:02d}", "")
                sa = re.sub(r"\D", "", strip_links(fields.get(f"RD{rd}-score{n:02d}", "")))
                sb = re.sub(r"\D", "", strip_links(fields.get(f"RD{rd}-score{n + 1:02d}", "")))
                a, b = resolve(ta), resolve(tb)
                win = a if "'''" in ta else b if "'''" in tb else (
                    a if sa and sb and int(sa) > int(sb) else b if sa and sb else None)
                matches.append({"round": ROUND[rd], "a": a, "b": b, "a_id": slug(a), "b_id": slug(b),
                                "score_a": int(sa) if sa else None, "score_b": int(sb) if sb else None,
                                "winner": win})
                n += 2
        out.append({"event_id": e["id"], "matches": matches})
    json.dump(out, open(D("data", "brackets.json"), "w"), indent=1, ensure_ascii=False)
    print(len(out), "brackets,", sum(len(b["matches"]) for b in out), "matches")


if __name__ == "__main__":
    main(*sys.argv[1:3])
