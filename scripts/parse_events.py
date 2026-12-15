"""Parse mtg.wiki's 'List of Pro Tour events' table into data/events.json.

Hand-curated fields (formats detail, notes) live in data/events_overrides.json
and are merged on top, so re-running this never loses curation.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from wiki import raw, strip_links, link_target, flag, page_url, ROOT


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


MONTHS = {m: i + 1 for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                           "september", "october", "november", "december"])}
COUNTRIES = {"usa": "USA", "united states": "USA", "netherlands": "NLD", "france": "FRA", "japan": "JPN", "spain": "ESP"}


def infobox(txt, key):
    m = re.search(r"^\s*\|\s*%s\s*=\s*(.*?)\s*(?:\}\})?$" % key, txt, re.M)
    return m.group(1).strip() if m else ""


def label(fmt):
    """'Ixalan Booster draft, Standard Constructed' -> 'Standard†, Booster Draft' (the Top 8 was Constructed)."""
    parts = []
    for p in fmt.split(", "):
        lo = p.lower()
        name = ("Cube Draft" if "cube" in lo else "Booster Draft" if "draft" in lo else
                next((f for f in ("Standard", "Modern", "Pioneer", "Explorer", "Legacy", "Vintage") if f.lower() in lo), None))
        if name and name not in parts:
            parts.append(name)
    top = next((f for f in ("Standard", "Modern", "Pioneer", "Explorer") if f in parts), None)
    return ", ".join(f + ("†" if f == top else "") for f in parts)


PLAYERS = [r"(\d{2,3})-player event", r"\d+ of the (\d{2,3}) (?:competitors|players)", r"split the (\d{2,3}) players",
           r"best (\d{2,3}) players", r"(\d{2,3}) players (?:were invited|competed|participated|took part)",
           r"featur\w+ (?:just |only )?(\d{2,3}) (?:top )?(?:pro )?players", r"(\d{2,3}) players have been invited", r"only have (\d{2,3}) players"]


def first_day(s, year):
    """ISO date of the first day in '29–31 August 2012', 'November 13–15, 2026', 'August 30–September 1, 2019'."""
    m = re.search(r"(\d{1,2})\D{0,3}?\s*(?:[–-]\s*\d{1,2}\s+)?(%s)" % "|".join(MONTHS), s, re.I) \
        or re.search(r"(%s)\s+(\d{1,2})" % "|".join(MONTHS), s, re.I)
    if not m:
        return None
    day, mon = (m.group(1), m.group(2)) if m.group(1).isdigit() else (m.group(2), m.group(1))
    y = re.search(r"(20\d\d)", s)  # the 2019 World Championship was played in February 2020
    year = y.group(1) if y else year
    return f"{year}-{MONTHS[mon.lower()]:02d}-{int(day):02d}"


# Playoff size of each later World Championship, from its mtg.wiki page: 2012-2018 cut to a Top 4; 2019 played a
# double-elimination Top 8; 2021 and 2022 a Top 4 playoff; 2023 onward a single-elimination Top 8.
CUT = {"2012": 4, "2013": 4, "2014": 4, "2015": 4, "2016": 4, "2017": 4, "2018": 4, "2021": 4, "2022": 4}


def later_worlds(events):
    """World Championships after 2011 aren't in the Pro Tour list: read them from mtg.wiki's World Championship
    page (one row a year) and each event's infobox."""
    out = []
    for year, title in re.findall(r"^\|\s*\[\[((?:201[2-9]|20[2-9]\d) (?:World|Players) Championships?)\|(\d{4})\]\]", raw("World Championship"), re.M) and \
            [(y, t) for t, y in re.findall(r"^\|\s*\[\[((?:201[2-9]|20[2-9]\d) (?:World|Players) Championships?)\|(\d{4})\]\]", raw("World Championship"), re.M)]:
        txt = raw(title)
        date = first_day(infobox(txt, "date"), year)
        if not date:
            print("no date:", title)
            continue
        loc = strip_links(re.sub(r"\{\{flag\|[^}]*\}\}", "", infobox(txt, "location"))).strip()
        parts = [p.strip() for p in loc.split(",")]
        country = flag(infobox(txt, "location")) or COUNTRIES.get(parts[-1].lower()) \
            or ("USA" if parts[-1].lower() in ("hawaii", "hawai'i") else None)
        if "arena" in loc.lower() or "online" in loc.lower():
            city, country = "Online", None
        else:
            city = parts[0]
        fmt = strip_links(re.sub(r"''", "", infobox(txt, "format")))
        fmt = label(re.sub(r"\s*(,| and )\s*", ", ", fmt).strip(", "))
        att = re.sub(r"\D", "", infobox(txt, "attendance"))
        for pat in PLAYERS if not att else []:
            m = re.search(pat, txt)
            if m:
                att = m.group(1)
                break
        prev = [e for e in events if e["date"] < date]
        out.append({
            "id": slug(title), "name": title, "season": prev[-1]["season"] if prev else year,
            "kind": "worlds", "location": city, "country": country, "format_label": fmt, "date": date,
            "winner": strip_links(re.sub(r"\{\{flag\|[^}]*\}*", "", infobox(txt, "winner"))).strip(),
            "players": int(att) if att else None,
            "prize": re.sub(r"\{\{formatnum:(\d+)\}*", lambda m: f"{int(m.group(1)):,}", infobox(txt, "prizes")) or None,
            "wiki": title, "source_url": page_url(title),
        })
        if CUT.get(year):
            out[-1]["cut"] = CUT[year]
    return out


def main():
    txt = raw("List of Pro Tour events")
    table = txt.split('{| class="wikitable sortable"', 1)[1].split("\n|}", 1)[0]
    rows = re.split(r"\n\|-[^\n]*", table)[1:]
    events = []
    for row in rows:
        cells = [c for c in re.split(r"\n\|\s?", "\n" + row.strip()) if c != ""]
        cells = [re.sub(r"^align=\w+\|", "", c).strip() for c in cells]
        cells = [re.sub(r"<br\s*/?>", "; ", re.sub(r"<sup>.*?</sup>", "†", c)).strip() for c in cells]
        if len(cells) < 9:
            continue
        season, name, loc, country, fmt, date, prize, winner, players = cells[:9]
        title = link_target(name)
        nm = strip_links(name)
        year = date[:4]
        is_worlds = "World" in nm
        base = re.sub(r"^\d{4}(?:[–-]\d{2,4})?\s+", "", nm).replace("Pro Tour ", "pt ")
        eid = slug(f"{year} {base}")
        events.append({
            "id": eid,
            "name": nm,
            "season": strip_links(season),
            "kind": "worlds" if is_worlds else "pro-tour",
            "location": loc,
            "country": flag(country),
            "format_label": re.sub(r"\s*([,;])\s*;\s*", r"\1 ", strip_links(fmt)).strip(),
            "date": date,
            "winner": strip_links(winner),
            "players": int(re.sub(r"\D", "", strip_links(players)) or 0) or None,
            "prize": prize or None,
            "wiki": title,
            "source_url": page_url(title) if title else None,
        })
    have = {e["wiki"] for e in events}
    events += [w for w in later_worlds(events) if w["wiki"] not in have]
    events.sort(key=lambda e: e["date"])
    ov_path = os.path.join(ROOT, "data", "events_overrides.json")
    overrides = json.load(open(ov_path)) if os.path.exists(ov_path) else {}
    for e in events:
        # team Pro Tours cut to a Top 4 of teams; the wiki's standings may list 5th-8th, whose decks are kept
        if e["format_label"].lower().startswith("team"):
            e.update(cut=4, standings_cut=8)
        e.update(overrides.get(e["id"], {}))
    with open(os.path.join(ROOT, "data", "events.json"), "w") as f:
        json.dump(events, f, indent=1, ensure_ascii=False)
    print(len(events), "events")
    for e in events:
        if e["date"] < "2000":
            print(e["id"], "|", e["format_label"], "|", e["winner"])


if __name__ == "__main__":
    main()
