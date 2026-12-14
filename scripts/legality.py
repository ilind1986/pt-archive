"""Historical legality: which cards were legal / banned / restricted for a format spec on a date.

    L = Legality()
    L.sets_for(spec, date)   -> set of Scryfall set codes
    L.bans_at(fmt, date)     -> (banned names, restricted names)
    L.pool(spec, date)       -> {"legal": set(oid), "banned": set(oid), "restricted": set(oid), "sets": [...]}

spec is one entry of data/event_formats.json.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from resolve import Resolver, ROOT

D = lambda *p: os.path.join(ROOT, *p)
BASIC = {"Plains", "Island", "Swamp", "Mountain", "Forest", "Wastes"}
ANTE = re.compile(r"\bante\b", re.I)


class Legality:
    def __init__(self, resolver=None):
        self.r = resolver or Resolver()
        self.cards = self.r.cards
        self.std = json.load(open(D("data", "formats", "standard.json")))["windows"]
        # hand corrections to the parsed Standard timeline
        ovp = D("data", "formats", "standard_overrides.json")
        for o in (json.load(open(ovp))["windows"] if os.path.exists(ovp) else []):
            for w in self.std:
                if w["effective"] == o["effective"]:
                    w["sets"] = sorted(set(w["sets"]) | set(o.get("add", [])) - set(o.get("remove", [])))
        self.ext = json.load(open(D("data", "formats", "extended.json")))
        self.base = {k: v for k, v in json.load(open(D("data", "formats", "baselines.json"))).items() if not k.startswith("_")}
        self.changes = sorted(json.load(open(D("data", "bans.json"))), key=lambda c: c["effective"])
        # set code -> [oid] index, with the printing date for each
        self.by_set = {}
        for oid, c in self.cards.items():
            for s, rel in c["printings"]:
                self.by_set.setdefault(s, []).append((oid, rel))

    # ---- sets ----
    def standard_sets(self, date):
        cur = None
        for w in self.std:
            if w["effective"] <= date:
                cur = w
        return set(cur["sets"]) if cur else set()

    def extended_sets(self, date):
        if date < self.ext["start"]:
            return set()
        sets = set(self.ext["base_sets"])
        if self.ext.get("add_with_standard"):
            for w in self.std:
                if self.ext["start"] <= w["effective"] <= date:
                    sets |= set(w["sets"])
        for rot in self.ext.get("rotations", []):
            if rot["effective"] <= date:
                sets -= set(rot["remove"])
        return sets

    def sets_for(self, spec, date):
        t = spec["type"]
        if t == "standard":
            return self.standard_sets(date)
        if t == "extended":
            return self.extended_sets(date)
        return set(spec.get("sets") or [])

    # ---- bans ----
    def bans_at(self, fmt, date):
        banned, restricted, start = set(), set(), "0000"
        b = self.base.get(fmt)
        if b and b["date"] <= date:
            banned, restricted, start = set(b["banned"]), set(b["restricted"]), b["date"]
        for c in self.changes:
            if c["format"] != fmt or c["effective"] > date or c["effective"] < start:
                continue
            n, a = c["card"], c["action"]
            if a == "restricted_to_banned":
                banned |= restricted
                restricted = set()
            elif a == "ban":
                banned.add(n); restricted.discard(n)
            elif a == "unban":
                banned.discard(n)
            elif a == "restrict":
                restricted.add(n); banned.discard(n)
            elif a == "unrestrict":
                restricted.discard(n)
        return banned, restricted

    def _oids(self, names):
        out = set()
        for n in names:
            oid = self.r(n)
            if oid:
                out.add(oid)
        return out

    # ---- pool ----
    def pool(self, spec, date):
        sets = self.sets_for(spec, date)
        legal = set()
        for s in sets:
            # sets are explicit, so no release-date filter: early events used prerelease product
            legal.update(oid for oid, _ in self.by_set.get(s, []))
        if spec["type"] == "extended":
            for rot in self.ext.get("rotations", []):
                if rot["effective"] <= date:
                    legal |= self._oids(rot.get("keep_cards", []))
        fmt = spec.get("ban_format") or spec["type"]
        if spec["type"] == "limited":
            banned, restricted = set(), set()
        else:
            bn, rn = self.bans_at(fmt, date)
            banned, restricted = self._oids(bn), self._oids(rn)
            banned |= {oid for oid in legal if ANTE.search(self.cards[oid]["text"] or "")}
        return {"legal": legal, "banned": banned & legal | banned, "restricted": restricted, "sets": sorted(sets)}
