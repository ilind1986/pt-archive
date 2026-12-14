"""Export compact JSON for the website into site/public/data/.

  index.json          events, players, decks (for search), cards used in any deck
  events/<id>.json    one event: formats (sets, B&R), standings, bracket, decks, stats
"""
import glob, json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from legality import Legality, D
from build_pools import part_for

OUT = D("site", "public", "data")


def dump(obj, *path):
    p = os.path.join(OUT, *path)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w") as f:
        json.dump(obj, f, separators=(",", ":"), ensure_ascii=False)


COLOR_LABEL = re.compile(r"^[WUBRG]{1,5}$")


def limited_label(d, cards):
    """A limited deck's archetype is its colours; the source's section titles ("final draft") are not archetypes."""
    if d.get("archetype") and COLOR_LABEL.match(d["archetype"]):
        return d["archetype"] + (" sealed" if "sealed" in d["format"].lower() else " draft")
    n = {c: 0 for c in "WUBRG"}
    for q, oid, _ in d["main"]:
        c = cards.get(oid) if oid else None
        if c and "Land" not in c["type"]:
            for col in c["colors"]:
                n[col] += q
    cols = "".join(c for c in "WUBRG" if n[c] >= 2) or "Colorless"
    kind = "sealed" if "sealed" in (d["format"] + " " + (d.get("archetype") or "")).lower() else "draft"
    return f"{cols} {kind}"


def main():
    L = Legality()
    cards, sets = L.cards, json.load(open(D("build", "sets.json")))
    events = json.load(open(D("data", "events.json")))
    specs = json.load(open(D("data", "event_formats.json")))
    brackets = {b["event_id"]: b["matches"] for b in json.load(open(D("data", "brackets.json")))}
    players = json.load(open(D("data", "players.json")))
    used, deck_index, ev_index = set(), [], []

    for e in events:
        rec = {k: e.get(k) for k in ("id", "name", "date", "kind", "location", "country", "format_label",
                                     "winner", "players", "source_url")}
        rec["year"] = int(e["date"][:4])
        dk_path = D("data", "decks", e["id"] + ".json")
        if not os.path.exists(dk_path):
            rec["covered"] = False
            ev_index.append(rec)
            continue
        dk = json.load(open(dk_path))
        stats_path = D("build", "stats", e["id"] + ".json")
        stats = json.load(open(stats_path)) if os.path.exists(stats_path) else {}
        parts = []
        for p in specs.get(e["id"], []):
            fmt = p.get("ban_format") or p["type"]
            s = sorted(L.sets_for(p, e["date"]), key=lambda c: sets.get(c, {}).get("released") or "")
            b, r = (set(), set()) if p["type"] == "limited" else L.bans_at(fmt, e["date"])
            pool = L.pool(p, e["date"]) if s else None
            if pool:  # only list bans/restrictions that touch cards in the legal sets
                b = {n for n in b if L.r(n) in pool["legal"]}
                r = {n for n in r if L.r(n) in pool["legal"]}
            parts.append({"label": p["label"], "type": p["type"], "note": p.get("note"),
                          "sets": [{"code": c, "name": sets.get(c, {}).get("name", c.upper())} for c in s],
                          "banned": sorted(b), "restricted": sorted(r), "pool_size": len(pool["legal"]) if pool else None})
        decks = []
        for i, d in enumerate(dk["decks"]):
            for q, oid, _ in d["main"] + d["side"]:
                if oid:
                    used.add(oid)
            if d["limited"]:
                d = {**d, "archetype": limited_label(d, cards)}
            st = next((s for s in stats.get("decks", []) if s["player"] == d["player"] and s["format"] == d["format"]), {})
            decks.append({"i": i, "player": d["player"], "player_id": d.get("player_id"), "placing": d["placing"],
                          "archetype": d.get("archetype"), "family": d.get("family"), "format": d["format"],
                          "limited": d["limited"], "fidelity": d["fidelity"], "note": d.get("note"),
                          "source_url": d["source_url"], "main": d["main"], "side": d["side"],
                          "curve": st.get("curve"), "colors": st.get("colors"),
                          "lands": st.get("lands"), "creatures": st.get("creatures"), "spells": st.get("spells")})
            part = part_for(d, specs.get(e["id"], [])) or {}
            decks[-1]["type"] = part.get("type")
            deck_index.append({"e": e["id"], "y": int(e["date"][:4]), "t": part.get("type"), "i": i, "p": d["player"], "pid": d.get("player_id"), "pl": d["placing"],
                               "a": d.get("archetype"), "f": d.get("family"), "lim": d["limited"],
                               "c": sorted({oid for _, oid, _ in d["main"] if oid}),
                               "s": sorted({oid for _, oid, _ in d["side"] if oid})})
        rec.update(covered=True, n_decks=len(decks), n_top8=len(dk["standings"]),
                   with_deck=len({d["placing"] for d in decks}), parts=[p["label"] for p in parts],
                   families=stats.get("families"))
        ev_index.append(rec)
        dump({**rec, "formats": parts, "standings": dk["standings"], "bracket": brackets.get(e["id"], []),
              "decks": decks, "metagame": stats.get("metagame"), "top_cards": stats.get("top_cards")},
             "events", e["id"] + ".json")

    card_out = {}
    for oid in used:
        c = cards[oid]
        card_out[oid] = {"n": c["name"], "m": c["mana"], "c": c["cmc"], "t": c["type"], "pt": c["pt"],
                         "x": c["text"], "k": c["kw"], "col": c["colors"], "img": c["img"],
                         "first": c["printings"][0][1] if c["printings"] else None}
    dump({"generated": __import__("datetime").date.today().isoformat(),
          "events": ev_index,
          "players": [{"id": p["id"], "name": p["name"], "aliases": p["aliases"], "top8s": p["top8s"]} for p in players],
          "decks": deck_index, "cards": card_out}, "index.json")
    size = os.path.getsize(os.path.join(OUT, "index.json")) // 1024
    print(f"exported {sum(1 for e in ev_index if e.get('covered'))} events, {len(deck_index)} decks, "
          f"{len(card_out)} cards; index.json {size} KB")


if __name__ == "__main__":
    main()
