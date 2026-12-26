"""Exact opening odds. Conditions use the groups of deck.txt as numbers."""
import re
from math import comb

from .deck import Deck


def variable(group):
    return re.sub(r"\W", "_", group)


def hands(total, sizes, hand):
    """Every split of the hand over the card classes with its probability. The rest class comes last."""
    rest = total - sum(sizes)

    def walk(i, left, ways, taken):
        if i == len(sizes):
            if left <= rest:
                yield (*taken, left), ways * comb(rest, left)
            return
        for k in range(min(sizes[i], left) + 1):
            yield from walk(i + 1, left - k, ways * comb(sizes[i], k), (*taken, k))

    all_hands = comb(total, hand)
    for taken, ways in walk(0, hand, 1, ()):
        yield taken, ways / all_hands


def probability(deck, condition, hand=5):
    # cards that are in the same groups count as one class, so overlapping groups stay correct
    member = {}
    for g, names in deck.groups.items():
        for n in names:
            member.setdefault(n, set()).add(g)
    classes = {}
    for name, count in deck.main.items():
        key = frozenset(member.get(name, ()))
        if key:
            classes[key] = classes.get(key, 0) + count
    keys = list(classes)
    test = compile(condition, "condition", "eval")
    out = 0.0
    for taken, p in hands(deck.main.total(), [classes[k] for k in keys], hand):
        env = {variable(g): sum(t for t, k in zip(taken, keys) if g in k) for g in deck.groups}
        if eval(test, {"__builtins__": {}}, env):
            out += p
    return out


def report(path, conditions, hand=5):
    deck = Deck(path)
    conditions = conditions or [f"{variable(g)}>=1" for g in deck.groups]
    lines = [f"{deck.main.total()} cards, opening {hand}. Groups: " + ", ".join(
        f"{variable(g)} ({sum(deck.main[n] for n in names)})" for g, names in deck.groups.items())]
    lines += [f"{probability(deck, c, hand):7.1%}  {c}" for c in conditions]
    return "\n".join(lines)
