"""Archetype families for Constructed decks: aggro, tempo, midrange, control, ramp, combo, prison.

Three layers, strongest first:
  1. curated   data/archetype_families.json, "<event_id>|<player>" -> family
  2. name      the deck's archetype name against NAME_RULES (well-known archetypes and their family)
  3. inferred  the deck's main deck: what its cards do (features()), compared with every named deck from other
               events; the family of its nearest named neighbours (Neighbours), when it carries at least half the vote

Names carry the strategy a list of cards can hide (a combo deck's engine, a prison deck's lock), so a name that is
known wins over composition. Composition fills in everything else.
"""
import re

# Known archetype names. Checked in order; the first match wins. Words that say nothing about strategy (colours,
# "deck") are not here; "Black" or "White" alone used to read as aggro.
NAME_RULES = [
    # names that would otherwise be caught by a broader word below
    ("aggro", r"death (and|&) taxes|\bd&t\b"),
    ("midrange", r"niv-mizzet reborn|big red|raffine|\bsacrifice\b|\bsac\b|\bscam\b|\bcoco\b|collected company|\bfood\b|\bjund\b|\babzan\b"),
    ("control", r"astral slide|lightning rift|\bcycling\b|temur reclamation|\bwake\b|psychatog|\b4cc\b|draw.go"),
    ("ramp", r"ultimatum|\btron\b|urzatron|\bramp\b|\bomnath\b|\btitans?\b(?! shift)|nykthos|devotion to green|"
             r"cloudpost|12-post|field of the dead|eldrazi(?! aggro)"),
    ("prison", r"prison|stasis|winter orb|smokestack|\bstax\b|tangle wire|lantern|chalice|trinisphere|ponza|"
               r"armageddon box|land destruction|\btax(es)?\b"),
    ("combo", r"combo|storm|pros.?bloom|cadaverous bloom|recsur|academy|high tide|prosperity|trix|necro.?donate|"
              r"pandeburst|replenish|dream halls|enchantress|squandered|sneak (attack|and show)|show and tell|\boath\b|"
              r"forbidian|turbo|bargain|tinker|dredge|charbelcher|belcher|mana severance|hypergenesis|living end|"
              r"scapeshift|titan shift|valakut|ad nauseam|splinter twin|\btwin\b|kiki|pestermite|elf ?ball|reanimat|"
              r"griselbrand|goryo|neobrand|hogaak|arclight|phoenix|amulet|inverter|thassa'?s oracle|food chain|"
              r"\bturns\b|lotus field|lotus breach|aetherflux|saheeli|copycat|god-pharaoh|\bgpg\b|cascade crash|"
              r"crashing footfalls|rhinos?|marvel|nadu|underworld breach|doomsday|painter|channel fireball|cephalid|"
              r"heartless summoning|birthing pod|\bpod\b|kiln fiend|second sunrise|\beggs\b|living death|"
              r"fires of invention|creativity|worldspine|transmogrify|devoted druid|nexus of fate|dark depths|"
              r"heartbeat|enduring ideal|opposition|mind over matter|benzo|hermit|ascension"),
    ("control", r"control|millstone|permission|wildfire|the rack|parfait|tradewind|abeyance|necropotence|lauer|frenetic|"
                r"mystic caw|caw.?go|\bgo\b$|teferi|esper dragons|superfriends|planeswalkers|lessons?|stoneblade|"
                r"reveillark|counterpost|scepter chant|owling mine|opp-orb|rising waters"),
    ("tempo", r"tempo|\bfish\b|faeries?|\bspirits?\b|delver|\bflash\b|death's shadow|\bshadow\b|ninjas?|"
              r"merfolk|\bfae\b|caw-blade|threshold|countertop|counterbalance|drakes?"),
    ("aggro", r"aggro|sligh|burn|red deck|deck wins|\brdw\b|\bbdw\b|weenie|stompy|\bzoo\b|beatdown|suicide|"
              r"goblins?|rebels?|\belves\b|blue skies|affinity|tempered steel|humans?|vehicles|ramunap|prowess|"
              r"heroic|infect|slivers?|allies|landfall|knights?|vampires?|zombies?|cocoa|bugbind|deadguy|"
              r"mono-?red|atarka red|boros|tokens|hammer time|death and taxes|thalia|bogles?|hexproof|kuldotha|"
              r"\bred\b|soldiers?"),
    ("midrange", r"midrange|good stuff|goodstuff|\bjunk\b|\brock\b|\bnaya\b|\bdoran\b|\bmardu\b|\bsultai\b|"
                 r"\btemur\b|\bgolgari\b|\bbant\b|five-color|\b5c\b|domain|toolbox|\bgro\b|ernham|erhnam|"
                 r"haups|armageddon|geddon|energy|emerge|adventure|\bzur\b"),
]
NAME_RX = [(fam, re.compile(rx, re.I)) for fam, rx in NAME_RULES]


def by_name(arch):
    a = (arch or "").strip()
    if not a:
        return None
    for fam, rx in NAME_RX:
        if rx.search(a):
            return fam
    return None


RX = {
    "counter": re.compile(r"counter target (?:[\w ]+ )?spell|counter target (?:activated|triggered)|counter it unless", re.I),
    "removal": re.compile(r"(?:destroy|exile) target (?:[\w ,-]*?)?(?:creature|permanent|planeswalker)|"
                          r"deals? (?:\d+|x|that much) damage to (?:target|any target|another target)|"
                          r"target creature gets -\d|gets -x/-x|fights? (?:target|another|up to)|"
                          r"target (?:player|opponent) sacrifices|each opponent sacrifices|return target (?:[\w ]+ )?(?:creature|permanent|nonland permanent) to its owner", re.I),
    "sweeper": re.compile(r"(?:destroy|exile) all (?:creatures|nonland|other creatures|permanents)|"
                          r"damage to each (?:creature|other creature)|all creatures get -", re.I),
    "burn": re.compile(r"damage to any target|damage to target (?:player|opponent)|damage to each opponent|"
                       r"each opponent loses \d+ life|target player loses \d+ life", re.I),
    "draw": re.compile(r"draws? (?:two|three|four|x|\w+) cards|draw a card|look at the top|scry|surveil", re.I),
    "ramp": re.compile(r"add \{|add (?:one|two|three|x) mana|mana of any|search your library for (?:a|up to \w+) "
                       r"(?:basic )?(?:land|forest|plains|island|swamp|mountain)|put (?:a|up to \w+) land cards? onto the battlefield|"
                       r"you may play (?:an )?additional land", re.I),
    "tutor": re.compile(r"search your library for (?:a|an|up to \w+) (?!(?:basic )?(?:land|forest|plains|island|swamp|mountain))", re.I),
    "lock": re.compile(r"(?:can't|don't|doesn't) untap|cost \{\d\} more|costs? (?:\{\d\}|\d) more to cast|"
                       r"players? can't (?:cast|play|draw|search)|can't cast (?:more than|spells)|skip (?:your|their|his|each)|"
                       r"destroy all lands|each player sacrifices (?:a|an)? ?(?:land|permanent|creature)|"
                       r"unless (?:its|their|that player) controller pays|each player can't|nonbasic lands are mountains|"
                       r"can't be cast|can't attack you unless|play with the top card|lands don't untap", re.I),
    "win": re.compile(r"you win the game|loses the game|infinite|take an extra turn|extra turn after this one|"
                      r"for each (?:other )?(?:storm|spell cast before)|storm\b|untap all|copy target|copy it|"
                      r"put (?:onto the battlefield|it onto the battlefield) .* from (?:your|a) graveyard|"
                      r"return target creature card from your graveyard to the battlefield|reanimate", re.I),
}


def features(main, cards):
    """What a main deck does, counted in cards (copies included)."""
    f = dict.fromkeys(["n", "lands", "creatures", "threats", "cheap", "top", "cmc_sum", "counter", "removal", "sweeper",
                       "burn", "draw", "ramp", "tutor", "lock", "win", "evasive", "walkers"], 0)
    colors = set()
    for q, oid, _ in main:
        c = cards.get(oid) if oid else None
        if not c:
            continue
        f["n"] += q
        t, text = c["type"].split(" // ")[0], c.get("text") or ""
        colors |= set(c.get("colors") or [])
        if "Land" in t and "Creature" not in t:
            f["lands"] += q
            if RX["ramp"].search(text) and "Basic" not in t and len(re.findall(r"\{[WUBRGC]\}", text)) == 0 and "{C}{C}" in text:
                f["ramp"] += q  # Tron lands and the like
            continue
        cmc = c.get("cmc") or 0
        f["cmc_sum"] += cmc * q
        if cmc <= 2:
            f["cheap"] += q
        if cmc >= 5:
            f["top"] += q
        if "Creature" in t or "Vehicle" in t:
            f["creatures"] += q
            f["threats"] += q
            kw = {k.lower() for k in c.get("kw") or []}
            if kw & {"flying", "trample", "haste", "menace", "unblockable", "shadow", "prowess", "flash", "infect"}:
                f["evasive"] += q
        if "Planeswalker" in t:
            f["walkers"] += q
            f["threats"] += q
        for k in ("counter", "removal", "sweeper", "burn", "draw", "ramp", "tutor", "lock", "win"):
            if RX[k].search(text):
                f[k] += q
    spells = f["n"] - f["lands"]
    f["avg_cmc"] = round(f["cmc_sum"] / spells, 2) if spells else 0
    f["spells"] = spells
    f["colors"] = "".join(sorted(colors))
    return f


KEYS = ["creatures", "cheap", "top", "counter", "removal", "sweeper", "burn", "draw", "ramp", "tutor", "lock", "win",
        "lands", "evasive", "avg_cmc", "walkers"]
MODEL_FAMILIES = {"aggro", "tempo", "midrange", "control", "ramp"}  # combo and prison can't be read from card counts
K, MIN_SHARE = 9, 0.5


def vector(f):
    """A deck's features per 60 cards, with cheap spells as a share of all spells."""
    s = 60 / f["n"]
    v = {k: (f[k] if k == "avg_cmc" else f[k] * s) for k in KEYS}
    v["cheap"] = f["cheap"] / max(f["spells"], 1)
    return v


class Neighbours:
    """Nearest named decks, by card-role profile.

    Each feature is standardised over the reference decks; a deck takes the weighted vote of its K nearest named
    neighbours from other events. Held-out testing on the archive's own named decks (whole events left out):
    71% agreement over all decks, 75% on the 88% where the winning family has at least half the vote.
    """
    def __init__(self, ref):  # ref: [(event_id, archetype, family, features)]
        import statistics as st
        rows = [(e, a, fam, vector(f)) for e, a, fam, f in ref if fam in MODEL_FAMILIES and f["n"] >= 40]
        self.mu = {k: st.mean(r[3][k] for r in rows) for k in KEYS}
        self.sd = {k: st.pstdev(r[3][k] for r in rows) or 1 for k in KEYS}
        self.rows = [(e, a, fam, self.z(v)) for e, a, fam, v in rows]

    def z(self, v):
        return [(v[k] - self.mu[k]) / self.sd[k] for k in KEYS]

    def __call__(self, f, event_id):
        import math
        if f["n"] < 40 or not f["spells"]:
            return None, 0, []
        z = self.z(vector(f))
        near = sorted((math.dist(z, z2), fam, a) for e, a, fam, z2 in self.rows if e != event_id)[:K]
        vote = {}
        for d, fam, _ in near:
            vote[fam] = vote.get(fam, 0) + 1 / (d + 0.3)
        fam, w = max(vote.items(), key=lambda x: x[1])
        clean = lambda a: re.sub(r"^\w[\w ]*:\s*([^;]+).*$", r"\1", a or "").strip() or None  # "Standard: X; Block: Y"
        like = [a for a in dict.fromkeys(clean(a) for _, f2, a in near if f2 == fam) if a][:3]
        return fam, round(w / sum(vote.values()), 2), like


def classify(deck, cards, event_id, neighbours, curated=None):
    """{family, family_source, family_conf, family_like} for a Constructed deck; family None if nothing is sure enough."""
    if curated:
        return {"family": curated, "family_source": "curated"}
    fam = by_name(deck.get("archetype"))
    if fam:
        return {"family": fam, "family_source": "name"}
    fam, share, like = neighbours(features(deck["main"], cards), event_id)
    if fam and share >= MIN_SHARE:
        return {"family": fam, "family_source": "inferred", "family_conf": share, "family_like": like}
    return {"family": None, "family_source": None}
