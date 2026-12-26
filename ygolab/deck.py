"""deck.txt: '3 Card Name' lines under [main], [extra], [side], plus optional [group:name] lists of card names."""
from collections import Counter
from pathlib import Path

from . import ignis

SECTIONS = ("main", "extra", "side")


class Deck:
    def __init__(self, path):
        self.path = Path(path)
        self.main, self.extra, self.side = Counter(), Counter(), Counter()
        self.groups = {}
        section = None
        for n, raw in enumerate(self.path.read_text().splitlines(), 1):
            line = raw.split("#", 1)[0].strip()
            if not line:
                continue
            if line.startswith("["):
                section = line.strip("[]")
                if section.startswith("group:"):
                    self.groups[section[6:]] = []
                elif section not in SECTIONS:
                    raise ValueError(f"{path}:{n}: unknown section {line}")
            elif section is None:
                raise ValueError(f"{path}:{n}: line before the first section")
            elif section.startswith("group:"):
                self.groups[section[6:]].append(line)
            else:
                count, name = line.split(" ", 1)
                getattr(self, section)[name.strip()] += int(count)
        for g, names in self.groups.items():
            for name in names:
                if name not in self.main:
                    raise ValueError(f"{path}: group {g} has {name!r}, which is not in the Main Deck")

    def names(self):
        return self.main + self.extra + self.side

    def problems(self):
        out = []
        if not 40 <= self.main.total() <= 60:
            out.append(f"Main Deck has {self.main.total()} cards")
        for part in ("extra", "side"):
            if getattr(self, part).total() > 15:
                out.append(f"{part.title()} Deck has {getattr(self, part).total()} cards")
        out += [f"{n} copies of {c}" for c, n in self.names().items() if n > 3]
        return out


def code(name):
    c = ignis.find(name)
    if c is None:
        from . import carddb

        card = carddb.get(name)
        c = card and ignis.find(card["name"], card["id"])
    if c is None:
        raise ValueError(f"the engine has no card named {name!r}, the full name is needed")
    return c


def ydk(deck):
    out = []
    for part, head in (("main", "#main"), ("extra", "#extra"), ("side", "!side")):
        out.append(head)
        for name, n in getattr(deck, part).items():
            out += [str(code(name))] * n
    return "\n".join(out) + "\n"
