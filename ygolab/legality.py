"""TCG legality of a deck, from the current card data."""
from collections import Counter

from . import carddb


def check(deck):
    """(real problems, cards that only wait for an announced TCG set)"""
    out, waiting = deck.problems(), []
    for name, n in sorted(deck.names().items()):
        c = carddb.get(name)
        if not c:
            out.append(f"{name}: no such card, check the spelling")
            continue
        limit, label = carddb.status(c)
        if carddb.upcoming_set(c):
            waiting.append(f"{name}: {label}")
        elif n > limit:
            out.append(f"{name}: {n} in the list, {label}")
    return out, waiting


def from_duelingbook(deck_id):
    d = carddb.deckbuilder(deck_id)
    if d.get("action") == "Error" or "main" not in d:
        raise SystemExit(f"DuelingBook: {d.get('message', 'no deck found')}")
    lines = [f"# https://www.duelingbook.com/deck?id={deck_id} ({d.get('name')})"]
    for part in ("main", "extra", "side"):
        lines += ["", f"[{part}]"]
        lines += [f"{n} {name}" for name, n in Counter(c["name"] for c in d[part]).items()]
    return "\n".join(lines) + "\n"


def replace_list(path, text):
    """Puts a freshly imported list into an existing deck.txt and keeps its groups."""
    old = path.read_text() if path.exists() else ""
    at = old.find("[group:")
    path.write_text(text + ("\n" + old[at:] if at >= 0 else ""))
