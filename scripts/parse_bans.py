"""Parse mtg.wiki 'Banned and restricted cards/Timeline' into data/bans.json.

Each change: {announced: 'YYYY-MM', effective: 'YYYY-MM-DD', format, card, action, note?}
  action: ban | unban | restrict | unrestrict | restricted_to_banned (whole list)
  effective defaults to the 1st of the announced month; data/ban_effective_dates.json
  overrides it per (format, announced month) where a better date is known.

Also writes data/formats/standard.json from 'Standard/Timeline' (effective date -> sets).
"""
import json, os, re, sys
sys.path.insert(0, os.path.dirname(__file__))
from wiki import raw, page_url, ROOT

MONTHS = {m: i for i, m in enumerate(["january", "february", "march", "april", "may", "june", "july", "august",
                                       "september", "october", "november", "december"], 1)}
FORMAT_NAMES = {"standard": "standard", "type ii": "standard", "type 2": "standard", "extended": "extended",
                "vintage": "vintage", "type i": "vintage", "legacy": "legacy", "type 1.5": "legacy",
                "modern": "modern", "pioneer": "pioneer", "pauper": "pauper", "commander": "commander"}


def fmt_key(s):
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s).strip().lower()
    s = s.replace("'''", "")
    if "block" in s:
        return re.sub(r"\s*constructed\s*", "", s).strip()  # e.g. "urza's block"
    return FORMAT_NAMES.get(s, s)


def cards_in(s):
    return re.findall(r"<c>([^<]+)</c>", s) + re.findall(r"\{\{card\|([^|}]+)", s)


def action_of(sentence):
    s = sentence.lower()
    if "moved to the banned list" in s:
        return "restricted_to_banned"
    for word, act in (("unbanned", "unban"), ("unrestricted", "unrestrict"), ("banned", "ban"), ("restricted", "restrict")):
        if re.search(r"\b" + word + r"\b", s):
            return act
    return None


def parse_bans():
    txt = raw("Banned and restricted cards/Timeline")
    src = page_url("Banned and restricted cards/Timeline")
    out, year, month, day, parent = [], None, None, 1, None
    for line in txt.splitlines():
        m = re.match(r"^==\s*(\d{4})\s*==\s*$", line)
        if m:
            year, month = int(m.group(1)), None
            continue
        m = re.match(r"^===\s*([A-Za-z]+)(?:\s+(\d{1,2})(?:st|nd|rd|th)?)?\s*===\s*$", line)
        if m and year:
            month, day = MONTHS.get(m.group(1).lower()), int(m.group(2) or 1)
            continue
        if not (year and month and line.startswith("*")):
            continue
        line_day = day
        m = re.match(r"^\*+\s*'''(.+?):?'''\s*:?\s*(.*)$", line)  # "'''Pioneer''':" or "'''Pioneer:'''"
        if m:
            fmt, body = fmt_key(m.group(1)), re.sub(r"<ref.*?(/>|</ref>)", "", m.group(2))
            # an empty heading ("*'''Pioneer''':") is followed by "**Week 1: ..." sub-bullets (late 2019)
            parent = fmt if not body.strip() else None
        elif parent and line.startswith("**"):
            w = re.match(r"^\*\*\s*Week\s+\d+\s*:\s*(.*)$", line)
            if not w:
                continue
            fmt, body = parent, re.sub(r"<ref.*?(/>|</ref>)", "", w.group(1))
        else:
            continue
        # the announcement's own date, from its URL ("november-11-2019-pioneer-banned-announcement"), when the
        # month heading gives none
        d = re.search(r"([a-z]+)-(\d{1,2})-(\d{4})\b", line)
        if day == 1 and d and MONTHS.get(d.group(1)) == month and int(d.group(3)) == year:
            line_day = int(d.group(2))
        for sent in re.split(r"(?<=\.)\s+(?=<c>|\{\{card|[A-Z])", body):
            act = action_of(sent)
            if not act:
                continue
            ann = f"{year:04d}-{month:02d}"
            day_s = f"{line_day:02d}"
            if act == "restricted_to_banned":
                out.append({"announced": ann, "day": day_s, "format": fmt, "card": None, "action": act, "source": src})
                continue
            for c in cards_in(sent):
                out.append({"announced": ann, "day": day_s, "format": fmt, "card": c.strip(), "action": act, "source": src})
    eff_path = os.path.join(ROOT, "data", "ban_effective_dates.json")
    eff = json.load(open(eff_path)) if os.path.exists(eff_path) else {}
    for c in out:
        c["effective"] = eff.get(f'{c["format"]}|{c["announced"]}', {}).get("effective") or c["announced"] + "-" + c.pop("day")
        c.pop("day", None)
    with open(os.path.join(ROOT, "data", "bans.json"), "w") as f:
        json.dump(out, f, indent=1, ensure_ascii=False)
    print(len(out), "B&R changes;", len({c["format"] for c in out}), "formats")
    return out


def parse_standard_timeline():
    txt = raw("Standard/Timeline")
    rows = re.split(r"\n\|-[^\n]*", txt.split("==Timeline==", 1)[1])
    out = []
    for r in rows:
        m = re.search(r"\{\{ST\|([^|]*)\|", r)
        d = re.search(r"^\s*\|\s*(?:\{\{nowrap\|)?(\d{4}-\d{2}(?:-\d{2})?)", r.strip("\n"), re.M)
        if m and d:
            date = d.group(1) if len(d.group(1)) == 10 else d.group(1) + "-01"
            out.append({"effective": date, "sets": [s.strip().lower() for s in m.group(1).split(",") if s.strip()]})
    os.makedirs(os.path.join(ROOT, "data", "formats"), exist_ok=True)
    with open(os.path.join(ROOT, "data", "formats", "standard.json"), "w") as f:
        json.dump({"source": page_url("Standard/Timeline"), "windows": out}, f, indent=1)
    print(len(out), "Standard windows")


if __name__ == "__main__":
    parse_bans()
    parse_standard_timeline()
