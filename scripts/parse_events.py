"""Parse mtg.wiki's 'List of Pro Tour events' table into data/events.json.

Hand-curated fields (formats detail, notes) live in data/events_overrides.json
and are merged on top, so re-running this never loses curation.
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from wiki import raw, strip_links, link_target, flag, page_url, ROOT


def slug(s):
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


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
    ov_path = os.path.join(ROOT, "data", "events_overrides.json")
    overrides = json.load(open(ov_path)) if os.path.exists(ov_path) else {}
    for e in events:
        e.update(overrides.get(e["id"], {}))
    with open(os.path.join(ROOT, "data", "events.json"), "w") as f:
        json.dump(events, f, indent=1, ensure_ascii=False)
    print(len(events), "events")
    for e in events:
        if e["date"] < "2000":
            print(e["id"], "|", e["format_label"], "|", e["winner"])


if __name__ == "__main__":
    main()
