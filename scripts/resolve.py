"""Card-name resolution against the Scryfall index (build/cards.json).

resolver(name, before=date) -> oracle_id or None.
Order: data/aliases.json (hand-curated) -> exact (normalised) -> simple
plural / "xN" clean-up -> fuzzy match among cards printed before `before`.
Fuzzy hits are recorded in resolver.fuzzy so a human can review them
(scripts write them to data/review/).
"""
import difflib, json, os, re, unicodedata

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def norm(s):
    s = s.replace("’", "'").replace("‘", "'").replace("`", "'").replace("Æ", "Ae").replace("æ", "ae")
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z0-9' ]+", " ", s.replace("//", " "))
    return re.sub(r"\s+", " ", s).strip()


class Resolver:
    def __init__(self):
        self.cards = json.load(open(os.path.join(ROOT, "build", "cards.json")))
        self.by = {}
        real = [(oid, c) for oid, c in self.cards.items()
                if not (c["type"].startswith(("Card", "Token")) or "Conspiracy" in c["type"])]
        for oid, c in real:
            self.by.setdefault(norm(c["name"]), oid)
        for oid, c in real:  # then either face of a split, flip or double-faced card ("Liliana, Defiant Necromancer"),
            if " // " in c["name"]:  # never over a card whose own name it is ("Boltwave")
                for face in c["name"].split(" // "):
                    self.by.setdefault(norm(face), oid)
        ap = os.path.join(ROOT, "data", "aliases.json")
        self.aliases = {norm(k): v for k, v in (json.load(open(ap)).items() if os.path.exists(ap) else []) if not k.startswith("_")}
        self.fuzzy = {}  # raw name -> resolved name
        self._pool_cache = {}

    def _pool(self, before):
        if before not in self._pool_cache:
            legal = [(oid, c) for oid, c in self.cards.items() if c["printings"] and (c["printings"][0][1] or "9") < before]
            pool = {norm(f): oid for oid, c in legal if " // " in c["name"] for f in c["name"].split(" // ")}
            pool.update({norm(c["name"]): oid for oid, c in legal})  # full names win over faces
            self._pool_cache[before] = pool
        return self._pool_cache[before]

    def __call__(self, name, before=None):
        n = norm(name)
        if n.startswith("a ") and re.match(r"^A-\S", name.strip()) and n not in self.by:
            n = n[2:]  # an Alchemy rebalance ("A-Alrund, God of the Cosmos"): the archive keeps the original card
        if n in self.aliases:
            target = self.aliases[n]
            return None if target is None else self.by.get(norm(target))
        def existed(oid):  # a card first printed after the event can't be in the deck: treat as a typo
            return not before or (self.cards[oid]["printings"][0][1] or "9") < before
        if n in self.by and existed(self.by[n]):
            return self.by[n]
        n2 = re.sub(r"\s+x\s*\d+$", "", n)
        for cand in (n2, re.sub(r"s$", "", n2), re.sub(r"es$", "", n2), n2 + "s"):
            if cand in self.by and existed(self.by[cand]):
                return self.by[cand]
        pool = self._pool(before) if before else self.by
        hit = difflib.get_close_matches(n2, pool.keys(), n=1, cutoff=0.86)
        if hit:
            oid = pool[hit[0]]
            self.fuzzy[name] = self.cards[oid]["name"]
            return oid
        return None

    def name(self, oid):
        return self.cards[oid]["name"]


_FIXES = None


def fix_rows(event_id, player, rows, resolve, before=None):
    """Apply data/deck_fixes.json to one list's rows ([qty, oid, name]): per-deck corrections a global alias can't make."""
    global _FIXES
    if _FIXES is None:
        fp = os.path.join(ROOT, "data", "deck_fixes.json")
        _FIXES = json.load(open(fp))["fixes"] if os.path.exists(fp) else []
    out = rows
    for f in _FIXES:
        if f["event"] != event_id or norm(f["player"]) != norm(player):
            continue
        out = []
        for q, oid, name in rows:
            to = f["replace"].get(name)
            if to and (f.get("qty") is None or f["qty"] == q):
                oid = resolve.by.get(norm(to))
                name = to
            out.append([q, oid, name])
        rows = out
    return out
