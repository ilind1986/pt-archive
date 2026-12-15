"""Historical legality: which cards were legal / banned / restricted for a format spec on a date.

    L = Legality()
    L.sets_for(spec, date)   -> set of Scryfall set codes
    L.bans_at(fmt, date)     -> (banned names, restricted names)
    L.pool(spec, date)       -> {"legal": set(oid), "banned": set(oid), "restricted": set(oid), "sets": [...]}

spec is one entry of data/event_formats.json.
"""
import datetime, json, os, re, sys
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
        self.setinfo = json.load(open(D("build", "sets.json")))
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

    # Formats defined by a rule over set types and release dates (paper sets only).
    RULES = {
        "modern": (("core", "expansion"), "2003-07-28", {"mh1", "mh2", "mh3"}),
        "pioneer": (("core", "expansion"), "2012-10-05", set()),
        "legacy": (("core", "expansion", "masters", "draft_innovation", "commander", "starter", "duel_deck",
                    "from_the_vault", "spellbook", "premium_deck", "box", "planechase", "archenemy"), "1993-01-01", set()),
    }
    RULES["vintage"] = RULES["legacy"]

    def _released(self, code):
        return self.setinfo.get(code, {}).get("released") or "9999"

    def rule_sets(self, fmt, date):
        types, since, extra = self.RULES[fmt]
        sets = {c for c, v in self.setinfo.items() if not v.get("digital") and since <= self._released(c) <= date
                and (v["type"] in types or c in extra)}
        if fmt == "pioneer":
            # Pioneer is every set Standard-legal since Return to Ravnica, which also brings in the Standard-legal
            # starter products (Welcome Decks 2016 and 2017)
            sets |= {c for w in self.std if w["effective"] <= date for c in w["sets"] if since <= self._released(c) <= date}
        return sets

    def latest_set(self, date, types=("expansion",), slack_days=0):
        """Newest paper set of these types released on or before date (+slack, for events held at release)."""
        lim = (datetime.date.fromisoformat(date) + datetime.timedelta(days=slack_days)).isoformat()
        cands = [c for c, v in self.setinfo.items() if v["type"] in types and not v.get("digital") and self._released(c) <= lim]
        return max(cands, key=self._released) if cands else None

    def block_sets(self, date):
        """The newest block at the time (Scryfall block codes end in 2018; later 'blocks' are single sets)."""
        top = self.latest_set(date, ("expansion",))
        b = self.setinfo[top].get("block")
        if not b:
            return {top}
        return {c for c, v in self.setinfo.items() if v.get("block") == b and v["type"] == "expansion" and self._released(c) <= date}

    def ban_format(self, spec, date):
        """Ban list name for a part; a generic 'block' part uses its block's own list ('mirrodin block')."""
        fmt = spec.get("ban_format") or spec["type"]
        if fmt == "block":
            sets = self.sets_for(spec, date)
            if sets:
                first = min(sets, key=self._released)
                words = set(re.findall(r"[a-z']+", self.setinfo[first]["name"].lower()))
                known = {c["format"] for c in self.changes if c["format"].endswith(" block")}
                fmt = next((k for k in known if k.split()[0] in words), fmt)
        return fmt

    def sets_for(self, spec, date):
        t = spec["type"]
        if spec.get("sets"):
            return set(spec["sets"])
        if t == "standard":
            return self.standard_sets(date)
        if t == "extended":
            return self.extended_sets(date)
        if t in self.RULES:
            return self.rule_sets(t, date)
        if t == "block":
            return self.block_sets(date)
        return set()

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
        for s, lo, hi in spec.get("bonus") or []:  # bonus-sheet cards opened in draft boosters, by printing date
            legal.update(oid for oid, rel in self.by_set.get(s, []) if lo <= (rel or "") <= hi)
        legal |= self._oids(spec.get("bonus_cards") or [])  # a sheet's later-set half (Aether Revolt's Inventions)
        legal -= self._oids(spec.get("bonus_exclude") or []) - {oid for s in sets for oid, _ in self.by_set.get(s, [])}
        if spec["type"] == "extended":
            kept = set()
            for rot in sorted(self.ext.get("rotations", []), key=lambda r: r["effective"]):
                if rot["effective"] <= date:
                    kept = set() if rot.get("drop_kept") else kept | set(rot.get("keep_cards", []))
            legal |= self._oids(kept)
        fmt = self.ban_format(spec, date)
        if spec["type"] == "limited":
            banned, restricted = set(), set()
        else:
            bn, rn = self.bans_at(fmt, date)
            banned, restricted = self._oids(bn), self._oids(rn)
            banned |= {oid for oid in legal if ANTE.search(self.cards[oid]["text"] or "")}
        return {"legal": legal, "banned": banned & legal | banned, "restricted": restricted,
                "sets": sorted(sets | {s for s, _, _ in spec.get("bonus") or []})}
