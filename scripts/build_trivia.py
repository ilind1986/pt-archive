#!/usr/bin/env python3
"""Notes and the Almanac: facts the archive can state on its own, computed from the exported site data.

Runs after export_site.py and reads what the site serves (site/public/data/events/*.json and *.day2.json), so every
fact links to a deck the site can open. Writes:
  site/public/data/notes.json    {cards: {oid: [note]}, decks: {"<event>/deck|day2/<i>": [note]}, events: {id: [note]}}
                                 note = {k: kind, t: text, href?: route of the evidence}
  site/public/data/almanac.json  yearly composition trends (Top 8 and every list), winners against the field, records
  build/trivia_flags.json        lists the validator kept out of the facts (a cleanup queue)

Only lists that pass the validator feed a fact: every card resolved, at least 40 cards in the main deck, and no more
than four copies of a card (basic lands and "any number" cards aside). Facts say how many lists they rest on, and
nothing here guesses at reasons: the numbers are offered, the "why" is left to the reader and to coverage.

  python3 -I scripts/build_trivia.py
"""
import collections, glob, json, os, statistics

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SITE = os.path.join(ROOT, "site", "public", "data")
cards = json.load(open(os.path.join(ROOT, "build", "cards.json")))

FIELD_MIN = 40      # an event's published Day 2 field must be at least this big for field comparisons
WINNER_FIELD_MIN = 30  # lists in the winner's own format, for ranking the winner's deck
LABELLED_MIN = 0.7  # ... and this share of it must carry an archetype name for archetype comparisons


def many(oid):
    c = cards.get(oid) or {}
    return c.get("type", "").startswith("Basic") or "any number of cards named" in (c.get("text") or "")


def is_land(oid):
    return "Land" in (cards.get(oid) or {}).get("type", "")


def problems(d):
    out = []
    for part in ("main", "side"):
        out += [f"unread card: {n} ({part})" for _, o, n in d[part] if not o]
    if sum(q for q, *_ in d["main"]) < 40:
        out.append("main deck under 40 cards")
    for part in ("main", "side"):
        tot = collections.Counter()
        for q, o, *_ in d[part]:
            if o:
                tot[o] += q
        out += [f"{q} {cards[o]['name']} ({part})" for o, q in tot.items() if q > 4 and not many(o)]
    return out


def ordinal(n):
    return f"{n}{'th' if 10 <= n % 100 <= 20 else {1: 'st', 2: 'nd', 3: 'rd'}.get(n % 10, 'th')}"


def pct(x):
    return f"{x:.0%}" if x >= 0.01 else "under 1%"


def names(ps, k=4):
    ps = list(ps)
    return ", ".join(ps[:k]) + (f" and {len(ps) - k} more" if len(ps) > k else "")


def nonbasic(d):
    return {o for _, o, *_ in d["main"] if o and not many(o)}


def jac(a, b):
    return len(a & b) / (len(a | b) or 1)


GROUP_MIN = 0.35  # cards in common (Jaccard, nonbasic main deck) for two lists to count as the same deck


def card_groups(decks):
    """Where coverage didn't name the decks (or named them too loosely to count), group lists by shared cards.
    Greedy pass, one reassignment pass, then groups that end up with the same name are merged.
    Returns {id(deck): group name}. A group is named by its lists' most common coverage name, else its signature card."""
    cl = []
    for d in sorted(decks, key=lambda d: -len(nonbasic(d))):
        s = nonbasic(d)
        best = max(cl, key=lambda c: jac(s, c[0]), default=None)
        if best and jac(s, best[0]) >= GROUP_MIN:
            best[1].append(d)
            cnt = collections.Counter(o for m in best[1] for o in nonbasic(m))
            best[0] = {o for o, n in cnt.items() if n >= len(best[1]) / 2}
        else:
            cl.append([s, [d]])
    cores = [c[0] for c in cl]
    members = [[] for _ in cores]
    for d in decks:
        s = nonbasic(d)
        members[max(range(len(cores)), key=lambda i: jac(s, cores[i]))].append(d)
    freq_all = collections.Counter(o for d in decks for o in nonbasic(d))
    out = {}
    for core, ms in zip(cores, members):
        if not ms:
            continue
        names = (collections.Counter(m["archetype"] for m in ms if m.get("archetype") and m.get("stage") == "day2")
                 or collections.Counter(m["archetype"] for m in ms if m.get("archetype")))
        if names:
            name = names.most_common(1)[0][0]
        else:
            inside = collections.Counter(o for m in ms for o in nonbasic(m))
            sig = max(inside, key=lambda o: inside[o] / len(ms) - (freq_all[o] - inside[o]) / max(1, len(decks) - len(ms)))
            name = f"{cards[sig]['name']} deck"
        for m in ms:
            out[id(m)] = name
    return out


def avg_mv(d):
    spells = [(q, cards[o]["cmc"]) for q, o, *_ in d["main"] if o and not is_land(o)]
    n = sum(q for q, _ in spells)
    return sum(q * m for q, m in spells) / n if n else 0


def main():
    events = {}
    for f in sorted(glob.glob(os.path.join(SITE, "events", "*.json"))):
        if f.endswith(".day2.json"):
            continue
        ev = json.load(open(f))
        if ev.get("upcoming") or not ev.get("decks"):
            continue
        d2p = f[:-5] + ".day2.json"
        d2 = json.load(open(d2p))["decks"] if os.path.exists(d2p) else []
        events[ev["id"]] = (ev, d2)

    notes = {"cards": collections.defaultdict(list), "decks": collections.defaultdict(list), "events": collections.defaultdict(list)}
    flags = []
    lists = []  # every constructed list: (event, deck, href, top8?)
    for eid, (ev, d2) in events.items():
        for d in ev["decks"]:
            if not d.get("limited"):
                lists.append((ev, d, f"event/{eid}/deck/{d['i']}", True))
        for d in d2:
            lists.append((ev, d, f"event/{eid}/day2/{d['i']}", False))
    good = []
    for ev, d, href, t8 in lists:
        p = problems(d)
        if p:
            flags.append({"event": ev["id"], "player": d["player"], "href": href, "problems": p})
        else:
            good.append((ev, d, href, t8))
    print(f"{len(lists)} constructed lists, {len(flags)} kept out of the facts by the validator")

    # ---------- cards: across every list ----------
    regs = collections.defaultdict(set)          # oid -> players who registered it (main or side)
    first_reg = {}
    in_main, in_side = collections.Counter(), collections.Counter()
    in_t8, in_d2 = collections.Counter(), collections.Counter()
    span = {}
    for ev, d, href, t8 in good:
        main_ = {o for _, o, *_ in d["main"]}
        side_ = {o for _, o, *_ in d["side"]} - main_
        for o in main_ | side_:
            regs[o].add(d["player"])
            first_reg.setdefault(o, (ev, d, href))
            (in_t8 if t8 else in_d2)[o] += 1
        in_main.update(main_)
        in_side.update(side_)
        if t8:
            for o in main_:
                if many(o):
                    continue
                a = span.setdefault(o, [ev["date"], ev["date"], set()])
                a[0], a[1] = min(a[0], ev["date"]), max(a[1], ev["date"])
                a[2].add(ev["id"])
    for o, ps in regs.items():
        if len(ps) == 1 and not many(o):
            ev, d, href = first_reg[o]
            notes["cards"][o].append({"k": "only", "t": f"Only one player has registered it in any published list: {d['player']}, at {ev['name']}.", "href": href})
    for o, n in in_side.items():
        if n >= 20 and not in_main[o]:
            notes["cards"][o].append({"k": "side", "t": f"A sideboard card through and through: in {n} published sideboards, never once in a main deck."})
    for o, n in in_d2.items():
        if n >= 25 and not in_t8[o] and not many(o):
            notes["cards"][o].append({"k": "bridesmaid", "t": f"Played in {n} Day 2 lists, yet never in a Top 8 list."})
    for o, (a, b, evs) in span.items():
        yrs = int(b[:4]) - int(a[:4])
        if yrs >= 15:
            notes["cards"][o].append({"k": "span", "t": f"In Top 8 decks across {yrs} years, {a[:4]} to {b[:4]}, at {len(evs)} events."})

    # ---------- events: the field against the Top 8 ----------
    almanac_winners, over_all = [], []
    for eid, (ev, d2) in events.items():
        # the Top 8 players' Constructed decks (where the playoff was a draft, the ones they played in the Swiss)
        t8 = [d for d in ev["decks"] if not d.get("limited") and not problems(d)]
        rest = [d for d in d2 if not problems(d)]
        field = t8 + rest
        if len(rest) < FIELD_MIN or not t8:
            continue
        nfield = len(field)
        # one archetype name per event: a Top 8 deck takes the name of the Day 2 decks it's closest to
        named = [d for d in rest if d.get("archetype")]
        label = {}
        if len(named) >= LABELLED_MIN * len(rest):
            for d in t8:
                s = nonbasic(d)
                best = max(named, key=lambda x: len(s & nonbasic(x)) / (len(s | nonbasic(x)) or 1))
                sim = len(s & nonbasic(best)) / (len(s | nonbasic(best)) or 1)
                label[id(d)] = best["archetype"] if sim >= 0.4 else d.get("archetype")
            for d in rest:
                label[id(d)] = d.get("archetype")
        win = next((d for d in t8 if d.get("placing") == 1), None)
        # the winner against its own format's field: by coverage names where they're consistent, else by shared cards
        ffield = [d for d in field if win and d.get("format") == win.get("format")]
        nfield_w = len(ffield)
        pop = collections.Counter(label[id(d)] for d in ffield if label.get(id(d)))
        method = "names"
        if win and nfield_w >= WINNER_FIELD_MIN and not (label.get(id(win)) in pop and 5 <= len(pop) <= nfield_w / 4):
            g = card_groups(ffield)
            for d in ffield:
                label[id(d)] = g[id(d)]
            pop = collections.Counter(g.values())
            method = "cards"
        order = [a for a, _ in pop.most_common()]
        if True:
            if win and label.get(id(win)) in pop and nfield_w >= WINNER_FIELD_MIN and len(pop) >= 5:
                nfield, nall = nfield_w, nfield
                a = label[id(win)]
                rank = order.index(a) + 1
                ties = sum(1 for x in order if pop[x] == pop[a])
                share = pop[a] / nfield
                almanac_winners.append({"e": eid, "name": ev["name"], "y": ev["year"], "arch": a, "rank": rank,
                                        "share": round(share, 3), "n": nfield, "kinds": len(pop), "ties": ties, "method": method})
                where = "the field's most-played deck" if rank == 1 else f"the {ordinal(rank)} most-played deck in the field"
                notes["events"][eid].append({"k": "winner", "t": f"Won with {where}: {a}, {pop[a]} of {nfield} published Day 2 lists ({pct(share)})."})
                top = order[0]
                if not any(label.get(id(d)) == top for d in t8):
                    notes["events"][eid].append({"k": "favourite", "t": f"The most-played deck, {top} ({pct(pop[top] / nfield)} of the field), put nobody in the Top {len(t8)}."})
                nfield = nall
        # cards far more common in the Top 8 than in the field
        t8c = collections.Counter(o for d in t8 for o in {o for _, o, *_ in d["main"]} if not is_land(o) and not many(o))
        fc = collections.Counter(o for d in field for o in {o for _, o, *_ in d["main"]})
        over = []
        for o, k in t8c.items():
            fs = fc[o] / nfield
            if k >= 3 and fs <= 0.2 and (k / len(t8)) / fs >= 3:
                carriers = collections.Counter(label.get(id(d)) or d.get("archetype") or "unnamed deck"
                                               for d in t8 if o in {x for _, x, *_ in d["main"]})
                over.append(((k / len(t8)) / fs, o, k, fc[o], carriers))
        over.sort(key=lambda x: -x[0])
        kept = []
        for x in over:
            lift, o, k, f, carriers = x
            arch, kn = carriers.most_common(1)[0]
            same = [d for d in field if (label.get(id(d)) or d.get("archetype")) == arch]
            share_in_arch = sum(1 for d in same if o in {y for _, y, *_ in d["main"]}) / len(same) if same else 1
            # a card that's simply part of the deck that did well says nothing the deck doesn't: keep build choices
            # (played by under 60% of its archetype) and cards spread across several archetypes
            if len(carriers) >= 2 and kn < k or (arch != "unnamed deck" and len(same) >= 5 and share_in_arch <= 0.6):
                kept.append(x)
        for lift, o, k, f, carriers in kept[:2]:
            by = ", ".join(f"{a} ×{n}" if n > 1 else a for a, n in carriers.most_common())
            txt = (f"{cards[o]['name']} was in {k} of the {len(t8)} Top 8 lists but only {f} of {nfield} in the field "
                   f"({pct(f / nfield)}), about {lift:.0f}× its share. Top 8 decks with it: {by}.")
            # within one archetype: a build choice rather than a deck choice
            arch, kn = carriers.most_common(1)[0]
            same = [d for d in field if (label.get(id(d)) or d.get("archetype")) == arch]
            if arch != "unnamed deck" and kn >= 2 and len(same) >= 5:
                w = sum(1 for d in same if o in {x for _, x, *_ in d["main"]})
                t8same = sum(1 for d in t8 if (label.get(id(d)) or d.get("archetype")) == arch)
                if w < len(same):
                    txt += (f" Among {arch} lists it was a build choice: {w} of the field's {len(same)} played it, "
                            f"and {kn} of the {t8same} that reached the Top 8.")
            notes["events"][eid].append({"k": "over", "t": txt, "oid": o})
            notes["cards"][o].append({"k": "over", "t": f"At {ev['name']}: in {k} of {len(t8)} Top 8 lists but only {pct(f / nfield)} of the published field.", "href": f"event/{eid}"})
            over_all.append({"e": eid, "name": ev["name"], "y": ev["year"], "oid": o, "card": cards[o]["name"], "k": k, "t8": len(t8), "f": f, "n": nfield, "lift": round(lift, 1)})

        # decks: the same 75, and the field's extremes
        sig = collections.defaultdict(list)
        for d in field:
            if sum(q for q, *_ in d["main"]) >= 60:
                sig[(tuple(sorted((o, q) for q, o, *_ in d["main"])), tuple(sorted((o, q) for q, o, *_ in d["side"])))].append(d)
        for ds in sig.values():
            if len(ds) >= 2:
                for d in ds:
                    others = [x["player"] for x in ds if x is not d]
                    notes["decks"][key(eid, d)].append({"k": "twins", "t": f"The same 75 cards as {names(others)} registered at this event."})
        full = [d for d in field if sum(q for q, *_ in d["main"]) >= 60]
        for kind, fn, lo, word in [("lands", lambda d: sum(q for q, o, *_ in d["main"] if is_land(o)), True, "fewest lands"),
                                   ("lands", lambda d: sum(q for q, o, *_ in d["main"] if is_land(o)), False, "most lands"),
                                   ("mv", avg_mv, True, "lowest average mana value"),
                                   ("mv", avg_mv, False, "highest average mana value")]:
            vals = sorted(full, key=fn, reverse=not lo)
            if len(vals) > 1 and fn(vals[0]) != fn(vals[1]):
                v = fn(vals[0])
                shown = f"{v:.2f}" if kind == "mv" else str(v)
                notes["decks"][key(eid, vals[0])].append({"k": "extreme", "t": f"The {word} of the {len(full)} published lists at this event ({shown})."})

    # ---------- the Almanac ----------
    trend = {"top8": collections.defaultdict(lambda: collections.defaultdict(list)),
             "all": collections.defaultdict(lambda: collections.defaultdict(list))}
    for ev, d, href, t8 in good:
        if d.get("stage") == "swiss" or sum(q for q, *_ in d["main"]) not in (60, 61):
            continue
        y = ev["year"]
        m = {"lands": sum(q for q, o, *_ in d["main"] if is_land(o)),
             "creatures": sum(q for q, o, *_ in d["main"] if "Creature" in cards[o]["type"] and not is_land(o)),
             "mv": avg_mv(d),
             "singles": sum(1 for q, o, *_ in d["main"] if q == 1 and not many(o)),
             "side": sum(q for q, *_ in d["side"])}
        for scope in (["top8", "all"] if t8 else ["all"]):
            for k, v in m.items():
                trend[scope][y][k].append(v)
    trends = {scope: [{"y": y, "n": len(v["mv"]), **{k: round(statistics.mean(x), 2) for k, x in v.items()}}
                      for y, v in sorted(t.items())] for scope, t in trend.items()}

    def rec(title, items):
        return {"title": title, "items": items[:5]}
    full_good = [(ev, d, href, t8) for ev, d, href, t8 in good if sum(q for q, *_ in d["main"]) >= 60]
    lands = lambda d: sum(q for q, o, *_ in d["main"] if is_land(o))
    row = lambda ev, d, href, v: {"v": v, "who": d["player"], "e": ev["name"], "href": href}
    records = [
        rec("Biggest main decks", [row(ev, d, h, sum(q for q, *_ in d["main"])) for ev, d, h, _ in
                                   sorted(full_good, key=lambda x: -sum(q for q, *_ in x[1]["main"]))]),
        rec("Fewest lands", [row(ev, d, h, lands(d)) for ev, d, h, _ in sorted(full_good, key=lambda x: lands(x[1]))]),
        rec("Lowest average mana value, among winners", [row(ev, d, h, round(avg_mv(d), 2)) for ev, d, h, t8 in
                                                         sorted(full_good, key=lambda x: avg_mv(x[1])) if t8 and d.get("placing") == 1]),
        rec("Highest average mana value, among winners", [row(ev, d, h, round(avg_mv(d), 2)) for ev, d, h, t8 in
                                                          sorted(full_good, key=lambda x: -avg_mv(x[1])) if t8 and d.get("placing") == 1]),
        rec("Longest Top 8 careers", [{"v": f"{int(b[:4]) - int(a[:4])} years", "who": cards[o]["name"], "e": f"{a[:4]}–{b[:4]}, {len(evs)} events",
                                       "href": f"card/{o}"} for o, (a, b, evs) in sorted(span.items(), key=lambda kv: (int(kv[1][0][:4]) - int(kv[1][1][:4]), -len(kv[1][2])))]),
    ]
    almanac = {"trends": trends, "winners": sorted(almanac_winners, key=lambda w: w["y"]),
               "over": sorted((x for x in over_all if x["f"] >= 5), key=lambda x: -x["lift"])[:12], "records": records,
               "validated": len(good), "flagged": len(flags)}

    json.dump({k: dict(v) for k, v in notes.items()}, open(os.path.join(SITE, "notes.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(almanac, open(os.path.join(SITE, "almanac.json"), "w"), ensure_ascii=False, separators=(",", ":"))
    json.dump(flags, open(os.path.join(ROOT, "build", "trivia_flags.json"), "w"), indent=1, ensure_ascii=False)
    n = {k: sum(len(x) for x in v.values()) for k, v in notes.items()}
    print(f"notes: {n}; almanac: {len(almanac_winners)} winners against their field, {len(over_all)} over-performers; "
          f"notes.json {os.path.getsize(os.path.join(SITE, 'notes.json')) // 1024} KB")


def key(eid, d):
    return f"{eid}/{'day2' if d.get('stage') == 'day2' else 'deck'}/{d['i']}"


if __name__ == "__main__":
    main()
