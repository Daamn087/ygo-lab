"""Card texts, dates and legality from YGOPRODeck, cached in data/cards.json."""
import json
import re
import urllib.parse
import urllib.request
from functools import cache

from .paths import CARDS, DATA, UPCOMING

API = "https://db.ygoprodeck.com/api/v7/"
LIMITS = {"Forbidden": 0, "Banned": 0, "Limited": 1, "Semi-Limited": 2}


def fetch(url, timeout=120):
    req = urllib.request.Request(url, headers={"User-Agent": "ygo-lab (private research tool)"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read(), r.headers


def download():
    """Returns the raw card list and the database version."""
    version = json.loads(fetch(API + "checkDBVer.php")[0])[0]
    cards = json.loads(fetch(API + "cardinfo.php?misc=yes")[0])["data"]
    return cards, version


def store(cards, version):
    DATA.mkdir(exist_ok=True)
    CARDS.write_text(json.dumps({"version": version, "cards": cards}, separators=(",", ":")))
    load.cache_clear()
    index.cache_clear()


@cache
def load():
    if not CARDS.exists():
        raise SystemExit("No card data yet. Run: ./lab setup")
    return json.loads(CARDS.read_text())


@cache
def index():
    out = {}
    for c in load()["cards"]:
        out.setdefault(c["name"].lower(), c)
    return out


def misc(c):
    return (c.get("misc_info") or [{}])[0]


def tcg_date(c):
    return misc(c).get("tcg_date")


def limit(c):
    return LIMITS.get((c.get("banlist_info") or {}).get("ban_tcg"), 3)


@cache
def announced():
    return json.loads(UPCOMING.read_text())


def upcoming_set(c):
    """(set, TCG date) for a card of an announced TCG set, found by its pre-release number."""
    beta = misc(c).get("beta_id") or 0
    for name, s in announced().items():
        if s["beta_ids"][0] <= beta <= s["beta_ids"][1] and not tcg_date(c):
            return name, s["tcg_date"]
    return None


def status(c):
    """(copies you may play in the TCG today, readable label)."""
    date = tcg_date(c)
    if not date and (coming := upcoming_set(c)):
        return 0, f"TCG from {coming[1]} in {coming[0]}"
    if not date:
        when = f", OCG since {misc(c)['ocg_date']}" if misc(c).get("ocg_date") else ""
        return 0, "not released in the TCG" + when
    n = limit(c)
    return n, {0: "Forbidden", 1: "Limited (1)", 2: "Semi-Limited (2)", 3: "legal"}[n] + f", TCG since {date}"


def get(name):
    return index().get(name.lower())


def search_name(text):
    """Exact match, else every card whose name has all the words."""
    if c := get(text):
        return [c]
    words = text.lower().split()
    return [c for n, c in index().items() if all(w in n for w in words)]


def one_line(c):
    kind = c.get("humanReadableCardType", c["type"])
    bits = [kind]
    if "Monster" in c["type"]:
        lv = c.get("level")
        head = f"Link-{c['linkval']}" if c.get("linkval") else f"{'Rank' if 'XYZ' in c['type'].upper() else 'Level'} {lv}"
        bits = [head, c.get("attribute", ""), c["race"], kind, f"{c.get('atk')}/{c.get('def') if c.get('def') is not None else '-'}"]
    else:
        bits = [f"{c['race']} {c['type']}"]
    return f"{c['name']} [{' '.join(str(b) for b in bits if b)}] ({status(c)[1]})"


def full(c):
    return one_line(c) + "\n" + c["desc"].replace("\r\n", "\n")


def number_test(spec, value):
    """'4', '<=4', '>=2000', '3-5'"""
    if value is None:
        return False
    if m := re.fullmatch(r"(\d+)-(\d+)", spec):
        return int(m[1]) <= value <= int(m[2])
    op, n = re.fullmatch(r"(<=|>=|<|>|=)?(\d+)", spec).groups()
    n = int(n)
    return {"<=": value <= n, ">=": value >= n, "<": value < n, ">": value > n}.get(op, value == n)


def find(text=(), without=(), name=None, kind=None, attribute=None, race=None, archetype=None, level=None, link=None,
         atk=None, defense=None, everything=False, upcoming=False):
    """text/without: regular expressions on the card text. By default only cards you may play in the TCG."""
    want = [re.compile(t, re.I | re.S) for t in text]
    avoid = [re.compile(t, re.I | re.S) for t in without]
    eq = lambda a, b: b is None or (a or "").lower() == b.lower()
    out = []
    for c in load()["cards"]:
        if c["type"] in ("Token", "Skill Card"):
            continue
        if not everything:
            ok = status(c)[0] > 0 or (upcoming and upcoming_set(c) is not None)
            if not ok:
                continue
        if name and not re.search(name, c["name"], re.I):
            continue
        full_type = " ".join([c["type"], c.get("humanReadableCardType", ""), *c.get("typeline", [])]).lower()
        if kind and not all(k in full_type or k == c["race"].lower() for k in kind.lower().split()):
            continue
        if not (eq(c.get("attribute"), attribute) and eq(c["race"], race) and eq(c.get("archetype"), archetype)):
            continue
        if level and not number_test(level, c.get("level")) or link and not number_test(link, c.get("linkval")):
            continue
        if atk and not number_test(atk, c.get("atk")) or defense and not number_test(defense, c.get("def")):
            continue
        desc = c["desc"].replace("\r\n", "\n")
        if all(w.search(desc) for w in want) and not any(a.search(desc) for a in avoid):
            out.append(c)
    return sorted(out, key=lambda c: tcg_date(c) or "9999", reverse=True)


def deckbuilder(deck_id):
    data, _ = fetch("https://www.duelingbook.com/php-scripts/load-deck.php?id=" + urllib.parse.quote(str(deck_id)))
    return json.loads(data)
