"""Export compact JSON for the website into site/public/data/.

  index.json          events, players, decks (for search), cards used in any deck
  events/<id>.json    one event: formats (sets, B&R), standings, bracket, decks, stats
"""
import datetime, glob, json, os, re, shutil, sys, unicodedata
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


BASICS = {"Plains": "W", "Island": "U", "Swamp": "B", "Mountain": "R", "Forest": "G"}


def deck_colors(d, cards):
    """Colour identity at a glance, in WUBRG order. Draft and sealed decks: the colours with three or more basic
    lands, since a splash runs one or two (falls back to the card count when the deck plays few basics).
    Otherwise: colours with at least two non-land cards in the main deck."""
    if d.get("limited"):
        b = {c: 0 for c in "WUBRG"}
        for q, _, name in d["main"]:
            col = BASICS.get(name.replace("Snow-Covered ", ""))
            if col:
                b[col] += q
        if sum(b.values()) >= 8:
            return "".join(c for c in "WUBRG" if b[c] >= 3)
    n = {c: 0 for c in "WUBRG"}
    for q, oid, _ in d["main"]:
        c = cards.get(oid) if oid else None
        if c and "Land" not in c["type"]:
            for col in c["colors"]:
                n[col] += q
    return "".join(c for c in "WUBRG" if n[c] >= 2)


GATHERER = json.load(open(D("data", "gatherer_sets.json")))
GATHERER_CODES = set(GATHERER["codes"])


def gatherer_code(code, info):
    """The code of the set's page on Gatherer, or None when Gatherer has no page for it (promos, theme decks)."""
    g = GATHERER["legacy"].get(code, code.upper())
    return g if g in GATHERER_CODES or (info.get("released") or "") >= "2025" and info.get("type") in ("expansion", "core", "masters", "draft_innovation") else None


GENERIC = {"", "decks", "deck", "top 8", "day 1", "limited", "draft"}


def own_arch(a, fmt):
    """"Standard: Psychatog; Block: UG Threshold" names both of a player's decks: keep the one for this deck's format."""
    if not a or not re.match(r"^[A-Z][\w ]+:\s", a):
        return a
    parts = dict((k.strip().lower(), v.strip()) for k, _, v in (x.partition(":") for x in a.split(";")))
    f = (fmt or "").lower()
    return next((v for k, v in parts.items() if v and (k in f or f in k)), None)


def clean_arch(a):
    """A standings row's deck name, without the wiki markup some rows carry (<c>…</c>, <br/>, prize cells, {{W}} symbols)."""
    if not a or "align=" in a or "formatnum" in a or a.startswith("|"):
        return None
    a = re.sub(r"<br\s*/?>", " · ", a)
    a = re.sub(r"<[^>]+>|\{\{[WUBRGC]\}\}", "", a)
    a = " · ".join(x.strip() for x in a.split(" · ") if x.strip() and not re.fullmatch(r"[\w ]+:", x.strip()))
    return a.strip() or None


def format_name(d, part, e):
    """A readable format for one deck: the source's heading ("Standard decks", "Top 8 Decks") cleaned up,
    falling back to the event format it belongs to when the heading names no format."""
    name = re.sub(r"\s*\bdecks?$", "", d["format"] or "", flags=re.I).strip()
    if name.lower() in GENERIC:
        label = re.sub(r"\s*\(.*?\)", "", (part or {}).get("label", "")).strip()
        if label and not label.lower().startswith("other"):
            name = label
        else:
            ev_label = (e.get("format_label") or "").replace("†", "").strip()
            if ev_label and "," not in ev_label and ev_label.lower() != "mixed":
                name = ev_label
    if name.lower() == "block":
        name = "Block Constructed"
    # team Limited events: the playoff was Team Rochester Draft, however the source headed the decks
    if d["limited"] and "team rochester" in (e.get("format_label") or "").lower() and "rochester" in name.lower():
        name = "Team Rochester Draft"
    return name[:1].upper() + name[1:].replace("constructed", "Constructed")


def limited_label(d, cards):
    """A limited deck's archetype is its colours; the source's section titles ("final draft") are not archetypes."""
    if d.get("archetype") and COLOR_LABEL.match(d["archetype"]):
        return d["archetype"] + (" sealed" if "sealed" in d["format"].lower() else " draft")
    cols = deck_colors({**d, "limited": True}, cards) or "Colorless"
    kind = "sealed" if "sealed" in (d["format"] + " " + (d.get("archetype") or "")).lower() else "draft"
    return f"{cols} {kind}"


IMG = "https://cards.scryfall.io/normal/front/"


def img_key(url):
    m = re.search(r"/([0-9a-f-]{36})\.jpg", url or "")
    return m.group(1).replace("-", "") if m else ""
pool_cards_rev = {}


def deck_use(decks):
    """oid -> [main decks, sideboard-only decks, main copies]"""
    use = {}
    for d in decks:
        main = {}
        for q, oid, _ in d["main"]:
            if oid:
                main[oid] = main.get(oid, 0) + q
        for oid, q in main.items():
            u = use.setdefault(oid, [0, 0, 0]); u[0] += 1; u[2] += q
        for oid in {oid for _, oid, _ in d["side"] if oid} - set(main):
            use.setdefault(oid, [0, 0, 0])[1] += 1
    return use


def pool_part(spec, pool, pdecks, cards, pool_cards, rel, d2decks=()):
    """Every legal card in one format of one event, and how the Top 8 decks used it.
    cards: [card index, set index, main decks, sideboard-only decks, main copies]; basic lands left out.
    day2: the same counts over the event's published Day 2 lists in this format, as [row, main, side, copies]."""
    use = deck_use(pdecks)
    use2 = deck_use(d2decks)
    d2rows = []
    sets = sorted(pool["sets"], key=lambda c: rel.get(c, {}).get("released") or "")
    rows, outside = [], []
    for oid in pool["legal"]:
        c = cards[oid]
        if c["type"].startswith("Basic Land"):
            continue
        if oid not in pool_cards:
            pool_cards[oid] = len(pool_cards)
            pool_cards_rev[pool_cards[oid]] = oid
        home = next((p[0] for p in c["printings"] if p[0] in pool["sets"]), sets[0])
        u = use.get(oid)
        if oid in use2:
            d2rows.append([len(rows)] + use2[oid])
        rows.append([pool_cards[oid], sets.index(home)] + (u if u else []))  # never-played cards: [card, set] only
    for oid in use:
        if oid not in pool["legal"] and not cards[oid]["type"].startswith("Basic Land"):
            outside.append(cards[oid]["name"])
    out = {"label": spec["label"], "type": spec["type"], "n_decks": len(pdecks),
           "sets": sets, "cards": rows, "outside": sorted(outside)}
    if d2decks:
        out["day2"] = {"n": len(d2decks), "use": d2rows}
    return out


def main():
    L = Legality()
    cards, sets = L.cards, json.load(open(D("build", "sets.json")))
    events = json.load(open(D("data", "events.json")))
    specs = json.load(open(D("data", "event_formats.json")))
    brackets = {b["event_id"]: b["matches"] for b in json.load(open(D("data", "brackets.json")))}
    players = json.load(open(D("data", "players.json")))
    def nkey(n):  # names compared without accents, case or punctuation ("Marcio" = "Márcio", "Jr." = ", Jr.")
        return re.sub(r"[^a-z]", "", unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower())
    pid_by_name = {nkey(n): p["id"] for p in players for n in [p["name"], *p["aliases"]]}

    def members(name):
        """A team row ("A; B; C (Team)"): each member's name and player id, and the team's name."""
        if ";" not in name:
            return {}
        team = re.search(r"\(([^()]*)\)\s*$", name)
        names = [re.sub(r"\s*\(.*?\)", "", n).strip() for n in name.split(";")]
        return {"members": [{"name": n, "id": pid_by_name.get(nkey(n))} for n in names if n],
                **({"team": team.group(1)} if team else {})}

    used, deck_index, ev_index = set(), [], []
    used2, day2_index = set(), []  # Day 2 decks beyond the Top 8: a separate index the site loads on demand
    for f in glob.glob(os.path.join(OUT, "events", "*.day2.json")):
        os.remove(f)
    shutil.rmtree(os.path.join(OUT, "pools"), ignore_errors=True)  # rebuilt below; indices are remapped in place
    pool_cards = {}  # oid -> index into pool-cards.json, shared by every event's pool file

    for e in sorted(events, key=lambda e: e["date"]):  # the wiki's list is not always in date order
        rec = {k: e.get(k) for k in ("id", "name", "date", "kind", "location", "country", "format_label",
                                     "winner", "players", "source_url")}
        rec["year"] = int(e["date"][:4])
        if rec.get("location"):  # wiki link markup: [[MTG Arena|Online]] -> Online
            rec["location"] = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", rec["location"])
        dk_path = D("data", "decks", e["id"] + ".json")
        if not os.path.exists(dk_path):
            rec["covered"] = False
            ev_index.append(rec)
            continue
        dk = json.load(open(dk_path))
        stats_path = D("build", "stats", e["id"] + ".json")
        stats = json.load(open(stats_path)) if os.path.exists(stats_path) else {}
        parts, pools = [], []
        for p in specs.get(e["id"], []):
            fmt = L.ban_format(p, e["date"])
            s = sorted(L.sets_for(p, e["date"]), key=lambda c: sets.get(c, {}).get("released") or "")
            s += [c for c, _, _ in p.get("bonus") or [] if c not in s]  # bonus sheets opened in the boosters
            b, r = (set(), set()) if p["type"] == "limited" else L.bans_at(fmt, e["date"])
            pool = L.pool(p, e["date"]) if s else None
            pools.append(pool)
            if pool:  # only list bans/restrictions that touch cards in the legal sets
                b = {n for n in b if L.r(n) in pool["legal"]}
                r = {n for n in r if L.r(n) in pool["legal"]}
            parts.append({"label": p["label"], "type": p["type"], "note": p.get("note"),
                          "sets": [{"code": c, "name": sets.get(c, {}).get("name", c.upper()), "g": gatherer_code(c, sets.get(c, {}))} for c in s],
                          "banned": sorted(b), "restricted": sorted(r), "pool_size": len(pool["legal"]) if pool else None,
                          # image keys for every listed card, so a banned card that was never played still previews
                          "imgs": {n: img_key(cards[o]["img"]) for n in b | r
                                   if (o := L.r(n)) and o in cards and cards[o].get("img")}})
        decks = []
        for i, d in enumerate(dk["decks"]):
            for q, oid, _ in d["main"] + d["side"]:
                if oid:
                    used.add(oid)
            if d["limited"]:
                d = {**d, "archetype": limited_label(d, cards)}
            st = next((s for s in stats.get("decks", []) if s["player"] == d["player"] and s["format"] == d["format"]), {})
            decks.append({"i": i, "player": d["player"], "player_id": d.get("player_id"), "placing": d["placing"],
                          "archetype": own_arch(d.get("archetype"), d["format"]), "family": d.get("family"), "family_source": d.get("family_source"),
                          "family_conf": d.get("family_conf"), "family_like": d.get("family_like"), "format": d["format"],
                          "limited": d["limited"], "fidelity": d["fidelity"], "note": d.get("note"),
                          "source_url": d["source_url"], "main": d["main"], "side": d["side"],
                          "curve": st.get("curve"), "colors": st.get("colors"),
                          "lands": st.get("lands"), "creatures": st.get("creatures"), "spells": st.get("spells")})
            part = part_for(d, specs.get(e["id"], [])) or {}
            decks[-1]["type"] = part.get("type")
            decks[-1]["format"] = format_name(d, part, e)
            decks[-1]["c"] = deck_colors(d, cards)
            # mixed-format events: the playoff (†) part's decks are the Top 8 decks; the rest were played in the Swiss
            ev_parts = specs.get(e["id"], [])
            known = len(ev_parts) > 1 and any(sp.get("default") for sp in ev_parts)  # the playoff part is known
            decks[-1]["stage"] = "swiss" if known and part and not part.get("default") else "top8"
            decks[-1]["_part"] = next((k for k, sp in enumerate(specs.get(e["id"], [])) if sp is part), None)
            deck_index.append({"e": e["id"], "y": int(e["date"][:4]), "t": part.get("type"), "i": i, "p": d["player"], "pid": d.get("player_id"), "pl": d["placing"], "k": deck_colors(d, cards),
                               "a": d.get("archetype"), "f": d.get("family"), "lim": d["limited"], "sw": int(decks[-1]["stage"] == "swiss"),
                               "c": sorted({oid for _, oid, _ in d["main"] if oid}),
                               "s": sorted({oid for _, oid, _ in d["side"] if oid})})
        rec["win"] = [{"c": deck_colors(d, cards), "a": d["archetype"], "f": d["format"] or None, "i": d["i"]}
                      for d in decks if d["placing"] == 1 and (d["stage"] == "top8" or not any(
                          x["placing"] == 1 and x["stage"] == "top8" for x in decks))]
        playoff = next((sp for sp in specs.get(e["id"], []) if sp.get("default")), None) if len(specs.get(e["id"], [])) > 1 else None
        if playoff:
            rec["playoff"] = playoff["label"]
            rec["playoff_unpublished"] = not any(d["stage"] == "top8" for d in decks)
        # an event not yet played has prize rows in place of a Top 8: no standings, bracket or "unpublished" playoff note
        upcoming = e["date"] > datetime.date.today().isoformat() or not any(s["player"] for s in dk["standings"])
        dk["standings"] = [] if upcoming else [{**s, "archetype": clean_arch(s.get("archetype")), **members(s["player"])}
                                               for s in dk["standings"] if s["player"]]
        if upcoming:
            rec.update(upcoming=True, playoff_unpublished=False)
        rec.update(covered=True, n_decks=len(decks), n_top8=sum(s["place"] <= e.get("cut", 8) for s in dk["standings"]), cut=e.get("cut", 8),
                   with_deck=len({d["placing"] for d in decks}), parts=[p["label"] for p in parts],
                   families=stats.get("families"))
        ev_index.append(rec)
        pool_parts = []
        d2p = D("build", "day2", e["id"] + ".json")
        d2all = json.load(open(d2p))["decks"] if os.path.exists(d2p) and not upcoming else []
        for k, (spec, pool) in enumerate(zip(specs.get(e["id"], []), pools)):
            if not pool:
                continue
            pdecks = [d for d in decks if d["_part"] == k]
            d2decks = [d for d in d2all if (part_for({**d, "limited": False}, specs.get(e["id"], [])) or {}) is spec]
            pool_parts.append(pool_part(spec, pool, pdecks, cards, pool_cards, sets, d2decks))
        for d in decks:
            del d["_part"]
        if pool_parts:
            dump({"event_id": e["id"], "parts": pool_parts}, "pools", e["id"] + ".json")
        rec["has_pool"] = bool(pool_parts)
        d2_path = D("build", "day2", e["id"] + ".json")
        if os.path.exists(d2_path) and not upcoming:
            d2 = json.load(open(d2_path))
            extra = []
            for d in d2["decks"]:
                if d["top8"]:
                    continue
                for q, oid, _ in d["main"] + d["side"]:
                    if oid:
                        used2.add(oid)
                part = part_for({**d, "limited": False}, specs.get(e["id"], [])) or {}
                j = len(extra)
                extra.append({"i": j, "player": d["player"], "player_id": d.get("player_id"), "place": d.get("place"),
                              "points": d.get("points"), "archetype": d.get("archetype"), "family": d.get("family"),
                              "family_source": d.get("family_source"), "family_conf": d.get("family_conf"),
                              "family_like": d.get("family_like"), "format": format_name({**d, "limited": False}, part, e),
                              "type": part.get("type"), "limited": False, "fidelity": d["fidelity"],
                              "source_url": d["source_url"], "main": d["main"], "side": d["side"],
                              "curve": d.get("curve"), "colors": d.get("colors"), "lands": d.get("lands"),
                              "creatures": d.get("creatures"), "spells": d.get("spells"), "c": deck_colors(d, cards), "stage": "day2"})
                day2_index.append({"e": e["id"], "y": int(e["date"][:4]), "t": part.get("type"), "i": j, "p": d["player"],
                                   "pid": d.get("player_id"), "pl": d.get("place"), "k": deck_colors(d, cards),
                                   "a": d.get("archetype"), "f": d.get("family"), "lim": False, "sw": 0, "d2": 1,
                                   "c": sorted({oid for _, oid, _ in d["main"] if oid}),
                                   "s": sorted({oid for _, oid, _ in d["side"] if oid})})
            cov = d2["coverage"]
            rec["day2"] = {"decks": len(extra), "field": d2["field"], "rule": cov.get("rule"),
                           "players": cov.get("day2_players"), "cut_known": cov.get("cut_known", True), "published": cov.get("published"),
                           "source": cov.get("source"), "url": cov.get("event_page"), "families": d2["families"]}
            dump({"event_id": e["id"], "coverage": cov, "decks": extra, "metagame": d2["metagame"],
                  "families": d2["families"], "top_cards": d2["top_cards"], "field": d2["field"]},
                 "events", e["id"] + ".day2.json")
        dump({**rec, "formats": parts, "standings": dk["standings"], "bracket": [] if upcoming else brackets.get(e["id"], []),
              "decks": decks, "metagame": stats.get("metagame"), "top_cards": stats.get("top_cards")},
             "events", e["id"] + ".json")

    order = sorted(pool_cards, key=lambda o: cards[o]["name"])
    remap = {o: i for i, o in enumerate(order)}
    for f in glob.glob(os.path.join(OUT, "pools", "*.json")):
        pf = json.load(open(f))
        for part in pf["parts"]:
            part["cards"] = [[remap[pool_cards_rev[c[0]]]] + c[1:] for c in part["cards"]]
        json.dump(pf, open(f, "w"), separators=(",", ":"), ensure_ascii=False)
    # name, mana, mana value, type, colours, Scryfall image id (hex, no dashes; the URL is rebuilt client-side)
    dump([[cards[o]["name"], cards[o]["mana"], cards[o]["cmc"], cards[o]["type"], "".join(cards[o]["colors"]),
           img_key(cards[o]["img"])] for o in order], "pool-cards.json")
    # Compact index: cards as arrays in a fixed order, decks refer to cards by position; rules text lives in
    # cards-text.json, which only the card page loads.
    ids = sorted(used, key=lambda o: cards[o]["name"])
    pos = {o: i for i, o in enumerate(ids)}
    card_rows = [[o, cards[o]["name"], cards[o]["mana"], cards[o]["cmc"], cards[o]["type"], cards[o]["pt"],
                  "".join(cards[o]["colors"]), (cards[o]["img"] or "").removeprefix(IMG),
                  cards[o]["printings"][0][1] if cards[o]["printings"] else None] for o in ids]
    for d in deck_index:
        d["c"] = [pos[o] for o in d["c"]]
        d["s"] = [pos[o] for o in d["s"]]
    dump({"generated": __import__("datetime").date.today().isoformat(),
          "events": ev_index,
          "players": [{"id": p["id"], "name": p["name"], "aliases": p["aliases"], "top8s": p["top8s"]} for p in players],
          "decks": deck_index, "cards": card_rows}, "index.json")
    # Day 2 index: cards the Top 8 index lacks are appended after its rows, so positions run on from there
    extra_ids = sorted(used2 - set(ids), key=lambda o: cards[o]["name"])
    pos2 = {**pos, **{o: len(ids) + i for i, o in enumerate(extra_ids)}}
    for d in day2_index:
        d["c"] = [pos2[o] for o in d["c"]]
        d["s"] = [pos2[o] for o in d["s"]]
    dump({"cards": [[o, cards[o]["name"], cards[o]["mana"], cards[o]["cmc"], cards[o]["type"], cards[o]["pt"],
                     "".join(cards[o]["colors"]), (cards[o]["img"] or "").removeprefix(IMG),
                     cards[o]["printings"][0][1] if cards[o]["printings"] else None] for o in extra_ids],
          "decks": day2_index}, "day2-index.json")
    dump({o: cards[o]["text"] for o in list(ids) + extra_ids}, "cards-text.json")
    card_out = card_rows
    size = os.path.getsize(os.path.join(OUT, "index.json")) // 1024
    print(f"exported {sum(1 for e in ev_index if e.get('covered'))} events, {len(deck_index)} decks, "
          f"{len(card_out)} cards; index.json {size} KB; Day 2: {len(day2_index)} more decks, "
          f"{os.path.getsize(os.path.join(OUT, 'day2-index.json')) // 1024} KB")


if __name__ == "__main__":
    main()
