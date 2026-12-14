"""Tiny helpers for reading mtg.wiki pages as raw wikitext, cached in cache/wiki/."""
import os, re, time, urllib.parse, urllib.request

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE = os.path.join(ROOT, "cache", "wiki")
BASE = "https://mtg.wiki/page/"


def page_url(title):
    return BASE + urllib.parse.quote(title.replace(" ", "_"))


def raw(title, follow=True):
    """Return raw wikitext for a page (cached). Follows #REDIRECT once."""
    os.makedirs(CACHE, exist_ok=True)
    fn = os.path.join(CACHE, re.sub(r"[^\w.-]+", "_", title) + ".txt")
    if not os.path.exists(fn):
        req = urllib.request.Request(page_url(title) + "?action=raw",
                                     headers={"User-Agent": "SpikeWeaver/0.1"})
        try:
            with urllib.request.urlopen(req) as r:
                txt = r.read().decode("utf-8")
        except urllib.error.HTTPError as e:
            if e.code == 404:
                txt = ""
            else:
                raise
        with open(fn, "w") as f:
            f.write(txt)
        time.sleep(1.0)  # be polite
    with open(fn) as f:
        txt = f.read()
    m = re.match(r"#REDIRECT\s*\[\[([^\]|#]+)", txt, re.I)
    if follow and m:
        return raw(m.group(1).strip(), follow=False)
    return txt


def strip_links(s):
    """[[a|b]] -> b, [[a]] -> a, {{flag|X}} -> '', '''x''' -> x"""
    s = re.sub(r"\{\{flag\|[^}]*\}\}", "", s, flags=re.I)
    s = re.sub(r"\[\[(?:[^\]|]*\|)?([^\]]*)\]\]", r"\1", s)
    s = re.sub(r"<ref[^>]*/>|<ref.*?</ref>", "", s, flags=re.S)
    s = s.replace("'''", "").replace("''", "")
    return s.strip()


def link_target(s):
    m = re.search(r"\[\[([^\]|]+)", s)
    return m.group(1).strip() if m else None


def flag(s):
    m = re.search(r"\{\{flag\|([^}|]+)", s, re.I)
    return m.group(1).strip() if m else None
