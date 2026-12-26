"""Downloads, and reports of what changed for our decks."""
import datetime
import shutil
import subprocess

from . import carddb, ignis, rulings
from .deck import Deck
from .paths import CARDS, CDB, DATA, DECKS, DELTA, DIST, LFLISTS, ROOT, SCRIPTS, SETS

GITHUB = "https://github.com/ProjectIgnis/"
REPOS = {SCRIPTS: "CardScripts", CDB: "BabelCDB", DELTA: "DeltaBagooska", LFLISTS: "LFLists"}


def git(*args, cwd=None):
    subprocess.run(["git", *args], cwd=cwd, check=True, stdout=subprocess.DEVNULL)


def pull():
    DATA.mkdir(exist_ok=True)
    for path, name in REPOS.items():
        if path.exists():
            git("fetch", "-q", "--depth", "1", "origin", cwd=path)
            git("reset", "-q", "--hard", "FETCH_HEAD", cwd=path)
        else:
            git("clone", "-q", "--depth", "1", GITHUB + name, str(path))
    if DIST.exists():
        shutil.rmtree(DIST)
    git("clone", "-q", "--depth", "1", "--filter=blob:none", "--sparse", GITHUB + "Distribution", str(DIST))
    git("sparse-checkout", "set", "config", cwd=DIST)
    for f in (ignis.cards, ignis.by_name, ignis.system_strings):
        f.cache_clear()


def setup():
    pull()
    carddb.store(*carddb.download())
    print(f"{len(carddb.load()['cards'])} cards, engine and scripts are ready in {DATA}")


def decks():
    return [Deck(f) for f in sorted(DECKS.glob("*/deck.txt"))]


def label(deck):
    return deck.path.parent.name


def interest(deck):
    """Archetypes and names a new card would have to mention to matter for this deck. Hand traps are left out."""
    plain = set(deck.groups.get("non-engine", ()))
    names = {n for n in (*deck.main, *deck.extra) if n not in plain}
    types = {c["archetype"] for n in names if (c := carddb.get(n)) and c.get("archetype")}
    return names, types


def relevant(card, deck):
    names, types = interest(deck)
    if card["name"] in names:
        return "in the deck"
    if card.get("archetype") in types:
        return f"archetype {card['archetype']}"
    for word in sorted(names | types):
        if f'"{word}"' in card["desc"]:
            return f'mentions "{word}"'
    return None


def section(title, cards, show=carddb.one_line):
    return [f"## {title} ({len(cards)})", "", *(f"- {show(c)}" for c in cards), ""] if cards else []


def for_decks(cards):
    out = []
    for deck in decks():
        hits = [(c, why) for c in cards if (why := relevant(c, deck))]
        if hits:
            out += [f"## For {label(deck)}", ""]
            for c, why in hits:
                out += [f"### {c['name']} ({why})", "", carddb.full(c), ""]
    return out


def compare(old, new):
    """Lists of cards per kind of change. old, new: {id: card}."""
    both = [(old[i], c) for i, c in new.items() if i in old]
    return {
        "New cards": [c for i, c in new.items() if i not in old],
        "Now released in the TCG": [c for o, c in both if carddb.tcg_date(c) and not carddb.tcg_date(o)],
        "TCG list changes": [c for o, c in both if carddb.limit(o) != carddb.limit(c)],
        "Changed texts": [c for o, c in both if o["desc"] != c["desc"]],
    }


def play_lines():
    """Plays every line of every deck again. Returns readable failures."""
    from .line import Line, LineError, Run

    failed, total = [], 0
    for f in sorted(DECKS.glob("*/lines/*.line")):
        total += 1
        try:
            Run(Line(f)).play()
        except (LineError, ValueError) as e:
            failed.append(str(e))
    return total, failed


def update():
    old = {c["id"]: c for c in carddb.load()["cards"]} if CARDS.exists() else {}
    before = carddb.load()["version"].get("database_version") if old else None
    pull()
    changed_rulings = rulings.refresh()
    cards, version = carddb.download()
    carddb.store(cards, version)
    new = {c["id"]: c for c in cards}
    changes = compare(old, new) if old else {}
    today = datetime.date.today().isoformat()
    out = [f"# Changes up to {today}", "", f"Card database {before} -> {version['database_version']}.", ""]
    touched = {c["id"]: c for group in changes.values() for c in group}
    out += for_decks(touched.values())
    for title, group in changes.items():
        out += section(title, group)
    total, failed = play_lines()
    out += ["## Combo lines", "", f"{total - len(failed)} of {total} still work.", *(f"- {f}" for f in failed), ""]
    if changed_rulings:
        out += [f"{len(changed_rulings)} stored rulings changed on the site and will be loaded again.", ""]
    if touched or failed or changed_rulings:
        path = SETS / "changes" / f"{today}.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("\n".join(out))
        print(f"{sum(map(len, changes.values()))} card changes, report: {path.relative_to(ROOT)}")
    else:
        print("Nothing changed.")
    print(f"{total - len(failed)} of {total} combo lines work")
    print("\n".join(failed))


def set_report(name):
    low = name.lower()
    cards = []
    for c in carddb.load()["cards"]:
        coming = carddb.upcoming_set(c)
        if any(low == s["set_name"].lower() for s in c.get("card_sets") or ()) or coming and coming[0].lower() == low:
            cards.append(c)
    if not cards:
        return f"No cards for the set {name!r}. Announced sets have to be in sets/upcoming.json."
    return "\n".join([f"# {name}", "", *for_decks(cards), *section("All cards", cards)])
