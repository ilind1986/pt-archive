"""Readers for Wizards' pre-2013 coverage pages (whole fields: player names come from each deck's own heading).

  div_decks(page)    2004-2013 wizards.com: <div class="deck"> blocks, <heading>Player[, N points]</heading>,
                     <div class="sub">archetype or "event, format"</div>, cards as 'N <a class="nodec">Card</a>'
  galv_decks(page)   2002-2004 Sideboard: each deck under a magic_galvtile2 cell with a <font size="+1"> heading
  plain_decks(page)  1999-2001 Sideboard Online: plain "Player" / "Main Deck" / "Sideboard" text

Each returns [(player, archetype or None, points or None, main [(q, name)], side [(q, name)])].
"""
import html, re

from fetch_magicgg import clean_name

EVENTISH = re.compile(r"(?i)pro tour|world|championship|grand prix|\b(standard|extended|block|modern|legacy|vintage)\b|\d{4}")


def _text(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s))).strip()


def _cards(block):
    return [(int(q), _text(n)) for q, n in re.findall(r"(\d{1,2})\s*<a\b[^>]*>(.*?)</a>", block, re.S)
            if _text(n) and not re.match(r"(?i)view|sample|download", _text(n))]


RECORD = re.compile(r"[,(]?\s*\b\d{1,2}-\d{1,2}(?:-\d{1,2})?\)?\s*$|^\s*\d{1,2}-\d{1,2}(?:-\d{1,2})?\s")  # "Sylvain Lauriol, 6-0", "(5-0-1)"


def _who(head):
    """'Luis Scott-Vargas, 30 points' -> (name, 30)."""
    head = RECORD.sub("", head).rstrip(" -–:,")
    head = re.sub(r"^\s*\d{1,2}-\d{1,2}(?:-\d{1,2})?[\s:,-]+", "", head)  # "6-0 Luis Scott-Vargas"
    m = re.search(r"[,(]\s*(\d+)\s*(?:pts|points?)\)?\s*$", head, re.I)
    pts = int(m.group(1)) if m else None
    name = head[:m.start()] if m else head
    name = re.split(r"\s+[-–]\s+", name)[0]
    return clean_name(re.sub(r"\s*\([^)]*\)", "", name)), pts


def div_decks(page):
    out = []
    for blk in re.split(r'<(?:div|table)\s+class="deck"\s*>', page)[1:]:
        h = re.search(r"<heading>(.*?)</heading>", blk, re.S)
        if not h:
            continue
        name, pts = _who(_text(h.group(1)))
        sub = re.search(r'<div class="sub">(.*?)</div>', blk, re.S)
        arch = _text(sub.group(1)) if sub else None
        if arch and (EVENTISH.search(arch) or not re.search(r"[A-Za-z]", arch)):
            arch = None
        sb = re.search(r'class="decktitle"[^>]*>\s*(?:<[^>]+>\s*)*Sideboard|class="cardgroup sideboard"', blk)
        main = _cards(blk[:sb.start()] if sb else blk)
        side = _cards(blk[sb.start():]) if sb else []
        if name and sum(q for q, _ in main) >= 30:
            out.append((name, arch or None, pts, main, side))
    return out


DECKWORD = re.compile(r"(?i)/|\b(control|aggro|deck|burn|tog|psychatog|reanimator|storm|combo|tempo|ramp|sligh|stompy|"
                      r"weenie|blue|black|red|green|white|mono|madness|tron|affinity|elves|goblins|zoo|draw|go|"
                      r"tide|fires|rock|landstill|oath|trix|wildfire|machine|aluren|opposition|threshold|beasts|wake|"
                      r"\w+/\w+)\b")


def _name_like(t):
    w = t.split()
    return 2 <= len(w) <= 5 and not DECKWORD.search(t) and all(x[:1].isupper() or x.lower() in ("de", "da", "van", "von", "der", "le", "la", "del", "dos", "di") for x in w)


def _cell_cards(cell):
    out = []
    cell = re.sub(r'(?is)<span class="decktotals">.*?</span>', " ", cell)
    cell = re.sub(r"(\d{1,2})\s*\n\s*(<a\b)", r"\1 \2", cell)  # "4 \n\t<a>Card</a>" (2002-2004 pages)
    for line in re.split(r"(?i)<br\s*/?>|\n", cell):
        t = _text(line)
        m = re.match(r"^(\d{1,2})\s*x?\s+(.{2,45}?)\s*$", t)
        if m and not re.match(r"(?i)(cards?|lands?|creatures?|spells?|other|sideboard)\b", m.group(2)):
            out.append((int(m.group(1)), m.group(2)))
    return out


def table_decks(page):
    """1999-2004 Sideboard pages: <font size="+1">Player</font><br>Archetype heading (or the other way round), then a
    row of card cells: the first two are the main deck, the third (a different background) the sideboard."""
    out = []
    parts = re.split(r'(?i)<font\s+size="?\+1"?\s*>', page)
    heads = []
    for blk in parts[1:]:
        head = re.match(r"(?is)(.*?)</font>(.*?)</p>", blk)
        a = b = ""
        if head:
            a, b = _text(head.group(1)), _text(re.sub(r"(?i)^\s*</b>\s*<br\s*/?>", "", head.group(2)))
            a = re.sub(r"^(?:Pro Tour|Worlds?|World Championships?)[^:]*:\s*", "", a)
        heads.append((a, b))
    # the page's own habit: player in the big heading, or in the line under it
    votes = sum((_name_like(b) and not _name_like(a)) - (_name_like(a) and not _name_like(b)) for a, b in heads)
    for blk, (a, b) in zip(parts[1:], heads):
        if not a:
            continue
        # a heading that carries a win-loss record is the player, whatever the page's habit
        if RECORD.search(a) and not RECORD.search(b):
            name, arch = a, b
        elif RECORD.search(b) and not RECORD.search(a):
            name, arch = b, a
        else:
            name, arch = (b, a) if votes > 0 else (a, b)
        cells = [c for c in re.findall(r"(?is)<td\b([^>]*)>(.*?)</td>", blk) if _cell_cards(c[1])]
        if not cells:
            continue
        if len(cells) >= 3:
            main_cells, side_cells = cells[:-1], cells[-1:]
        elif len(cells) == 2 and re.sub(r"\s+", "", cells[0][0]) != re.sub(r"\s+", "", cells[1][0]):
            main_cells, side_cells = cells[:1], cells[1:]
        else:
            main_cells, side_cells = cells, []
        main = [c for _, cell in main_cells for c in _cell_cards(cell)]
        side = [c for _, cell in side_cells for c in _cell_cards(cell)]
        n, pts = _who(name)
        if arch and re.search(r'cardname=|"|^\d{4} ', arch):
            arch = None  # a broken card link or an event title, not a deck name
        if n and sum(q for q, _ in main) >= 30:
            out.append((n, arch or None, pts, main, side))
    return out


def any_decks(page):
    """Whichever reader finds decks on this page."""
    from fetch_wizards import decks as group_decks
    if 'class="deck-group"' in page:
        return [(p, a, None, m, s) for p, a, m, s in group_decks(page)]
    if re.search(r'<(?:div|table)\s+class="deck"', page):
        return div_decks(page)
    return table_decks(page)

# ---- fetching archived pages ----
import hashlib, json, os, time, urllib.parse, urllib.request
from resolve import ROOT

CACHE = os.path.join(ROOT, "cache", "wayback")
UA = "SpikeWeaver/0.1 (fan-made Pro Tour history archive)"
_last = [0.0]
OFFLINE = False


def wb_raw(url):
    """The original bytes of an archived capture ('/web/<ts>/<url>' -> '/web/<ts>id_/<url>'), decoded as UTF-8 or,
    for 1999-2004 pages, Latin-1. Cached; requests 3 s apart with retries."""
    url = re.sub(r"/web/(\d+)(?:id_)?/", r"/web/\1id_/", url)
    path = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest())
    if os.path.exists(path):
        body = open(path, "rb").read()
    elif OFFLINE:
        return None
    else:
        body = b""
        for k in range(4):
            time.sleep(max(0.0, _last[0] + 3.0 - time.time()))
            _last[0] = time.time()
            try:
                body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=90).read()
                break
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    break
                time.sleep(20 * (k + 1))
            except Exception:
                time.sleep(20 * (k + 1))
        os.makedirs(CACHE, exist_ok=True)
        open(path, "wb").write(body)
    if not body:
        return None
    try:
        return body.decode("utf-8")
    except UnicodeDecodeError:
        return body.decode("latin-1")


def captures(original):
    """[(timestamp, length)] of every 200 capture of a page, largest first (newer captures are often cut short)."""
    q = "https://web.archive.org/cdx/search/cdx?" + urllib.parse.urlencode(
        {"url": original, "output": "json", "fl": "timestamp,length", "filter": "statuscode:200"})
    raw = wb_raw_plain(q)
    rows = json.loads(raw)[1:] if raw and raw.strip().startswith("[") else []
    return sorted(((t, int(n or 0)) for t, n in rows), key=lambda x: -x[1])


def wb_raw_plain(url):
    path = os.path.join(CACHE, hashlib.sha1(url.encode()).hexdigest())
    if os.path.exists(path):
        return open(path, encoding="utf-8", errors="replace").read()
    if OFFLINE:
        return None
    time.sleep(max(0.0, _last[0] + 3.0 - time.time()))
    _last[0] = time.time()
    try:
        body = urllib.request.urlopen(urllib.request.Request(url, headers={"User-Agent": UA}), timeout=90).read().decode("utf-8", "replace")
    except Exception:
        return None
    os.makedirs(CACHE, exist_ok=True)
    open(path, "w", encoding="utf-8").write(body)
    return body
