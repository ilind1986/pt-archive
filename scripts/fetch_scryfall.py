"""Download Scryfall bulk data (default_cards) and the set list into cache/,
then reduce them to compact indexes in build/:

  build/sets.json   code -> {name, released, type, parent, block, digital}
  build/cards.json  oracle_id -> {name, mana, cmc, type, pt, text, kw, colors, ci,
                                  img, printings: [[set, released], ...]}

Run:  python3 -I scripts/fetch_scryfall.py [--offline]
"""
import gzip, json, os, sys, time, urllib.error, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache")
BUILD = os.path.join(ROOT, "build")
HDR = {"User-Agent": "SpikeWeaver/0.1", "Accept": "application/json"}


def patiently(fn):
    """Retry fn when Scryfall is briefly unavailable (5xx, 429, dropped connections): waits 30 s, 1, 2, 4 and 8 min,
    so a short outage delays a deploy instead of failing it."""
    def run(*a):
        for k, wait in enumerate([30, 60, 120, 240, 480, None]):
            try:
                return fn(*a)
            except (urllib.error.HTTPError, urllib.error.URLError, ConnectionError, TimeoutError) as e:
                code = getattr(e, "code", None)
                if wait is None or (code is not None and code < 500 and code != 429):
                    raise
                print(f"Scryfall unavailable ({code or type(e).__name__}); retrying in {wait} s", flush=True)
                time.sleep(wait)
    return run


@patiently
def get(url):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=120) as r:
        return r.read()


@patiently
def download(url, dest):
    req = urllib.request.Request(url, headers=HDR)
    with urllib.request.urlopen(req, timeout=120) as r, open(dest + ".part", "wb") as f:
        while chunk := r.read(1 << 20):
            f.write(chunk)
    os.replace(dest + ".part", dest)


def fetch():
    os.makedirs(CACHE, exist_ok=True)
    bulk = json.loads(get("https://api.scryfall.com/bulk-data"))["data"]
    dc = next(b for b in bulk if b["type"] == "default_cards")
    url = dc.get("jsonl_download_uri") or dc["download_uri"]
    print("downloading", url)
    download(url, os.path.join(CACHE, "default_cards.jsonl.gz"))
    time.sleep(0.2)
    sets, url = [], "https://api.scryfall.com/sets"
    while url:
        page = json.loads(get(url))
        sets += page["data"]
        url = page.get("next_page")
        time.sleep(0.2)
    with open(os.path.join(CACHE, "sets.json"), "w") as f:
        json.dump(sets, f)


def face_img(c):
    if "image_uris" in c:
        return c["image_uris"].get("normal")
    faces = c.get("card_faces") or []
    if faces and "image_uris" in faces[0]:
        return faces[0]["image_uris"].get("normal")
    return None


def reduce():
    os.makedirs(BUILD, exist_ok=True)
    with open(os.path.join(CACHE, "sets.json")) as f:
        raw_sets = json.load(f)
    sets = {s["code"]: {"name": s["name"], "released": s.get("released_at"),
                        "type": s["set_type"], "parent": s.get("parent_set_code"),
                        "block": s.get("block_code"), "digital": s.get("digital", False)}
            for s in raw_sets}
    cards = {}
    with gzip.open(os.path.join(CACHE, "default_cards.jsonl.gz"), "rt") as f:
        for line in f:
            line = line.strip().rstrip(",")
            if not line or line in "[]":
                continue
            c = json.loads(line)
            oid = c.get("oracle_id") or (c.get("card_faces") or [{}])[0].get("oracle_id")
            if not oid or c.get("layout") in ("token", "double_faced_token", "emblem", "art_series"):
                continue
            e = cards.get(oid)
            if e is None:
                faces = c.get("card_faces") or [c]
                e = cards[oid] = {
                    "name": c["name"],
                    "mana": c.get("mana_cost", faces[0].get("mana_cost", "")),
                    "cmc": c.get("cmc", 0),
                    "type": c.get("type_line", ""),
                    "pt": f'{faces[0]["power"]}/{faces[0]["toughness"]}' if "power" in faces[0] else None,
                    "text": "\n//\n".join(x.get("oracle_text", "") for x in faces),
                    "kw": c.get("keywords", []),
                    "colors": c.get("colors", faces[0].get("colors", [])),
                    "ci": c.get("color_identity", []),
                    "img": None, "img_rank": None,
                    "printings": [],
                }
            rel = c.get("released_at")
            e["printings"].append([c["set"], rel])
            # keep the image of the OLDEST English paper printing: period-correct art that readers can read
            # (a non-English image only when no English printing has one)
            rank = (c.get("lang") != "en", rel or "9999")
            if not c.get("digital") and face_img(c) and (e["img_rank"] is None or rank < e["img_rank"]):
                e["img"], e["img_rank"] = face_img(c), rank
    for e in cards.values():
        e.pop("img_rank")
        e["printings"] = sorted({tuple(p) for p in e["printings"]}, key=lambda p: (p[1] or "", p[0]))
    with open(os.path.join(BUILD, "sets.json"), "w") as f:
        json.dump(sets, f, separators=(",", ":"))
    with open(os.path.join(BUILD, "cards.json"), "w") as f:
        json.dump(cards, f, separators=(",", ":"))
    print(f"{len(sets)} sets, {len(cards)} cards")


if __name__ == "__main__":
    if "--offline" not in sys.argv:
        fetch()
    reduce()
