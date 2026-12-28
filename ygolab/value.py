"""What is a board worth? Reads factors from a board and weighs them.

What a card can do comes from the tags in its EDOPro script, so no list of cards is needed. Conditions of an effect
("while you control ...") are not read: a negate counts even when its condition is not met.
"""
import math
import re
from collections import Counter
from functools import cache

from . import engine as E
from . import ignis

TOKEN = 0x4000
MONSTER, SPELL, TRAP = 0x1, 0x2, 0x4
QUICKPLAY, STAYS = 0x10000, 0x20000 | 0x40000 | 0x80000  # Continuous, Equip, Field
NEGATE = re.compile(r"CATEGORY_(NEGATE|DISABLE|DISABLE_SUMMON)\b")
REMOVE = re.compile(r"CATEGORY_(DESTROY|REMOVE|TODECK|CONTROL|POSITION|RELEASE)\b")
BOUNCE = re.compile(r"CATEGORY_TOHAND\b")
LOCK = re.compile(r"SetCode\(EFFECT_(CANNOT_(SPECIAL_SUMMON|SUMMON|ACTIVATE|TO_HAND|DRAW|ATTACK|BP)|DISABLE|SKIP_\w+)\b")
OTHERS = re.compile(r"SetTargetRange\((0,\s*(1|LOCATION)|1,\s*1|LOCATION_\w+,\s*LOCATION)")


@cache
def roles(code):
    """{(where, what)}: where is hand, field, set or gy, what is negate, stop (other disruption), quick, lock or reuse."""
    card = ignis.cards().get(code)
    script = E.source(f"c{code}.lua") or card and card["alias"] and E.source(f"c{card['alias']}.lua")
    if not card or not script:
        return frozenset()
    text = re.sub(r"--.*", "", script.decode("utf-8", "replace"))
    text = text.partition("function s.initial_effect")[2].partition("\nend")[0]
    from_hand = "ACT_IN_HAND" in text or "ACT_IN_NTPHAND" in text
    out = set()
    for effect in text.split("Effect.CreateEffect")[1:]:
        quick = "EFFECT_TYPE_QUICK" in effect
        cast = "EFFECT_TYPE_ACTIVATE" in effect and card["type"] & (TRAP | QUICKPLAY)
        spot = re.search(r"SetRange\(([^)]*)\)", effect)
        spot = spot[1] if spot else ""
        if quick or cast:
            what = ("negate" if NEGATE.search(effect) else
                    "stop" if REMOVE.search(effect) or BOUNCE.search(effect) and "CATEGORY_SEARCH" not in effect else "quick")
            if cast:
                out.add(("set", what))
                if from_hand:
                    out.add(("hand", what))
            for loc, where in (("HAND", "hand"), ("MZONE", "field"), ("SZONE", "field"), ("ONFIELD", "field"), ("GRAVE", "gy")):
                if quick and loc in spot:
                    out.add((where, what))
        elif "GRAVE" in spot:
            out.add(("gy", "reuse"))
        if "EFFECT_TYPE_FIELD" in effect and LOCK.search(effect) and OTHERS.search(effect) and re.search("MZONE|SZONE|FZONE|ONFIELD", spot):
            out.add(("field", "lock"))
    if card["type"] & (TRAP | QUICKPLAY) and not any(where == "set" for where, _ in out):
        out.add(("set", "quick"))
    return frozenset(out)


# In hand cards. The first group comes from tools/fit_value.py: 1,416 duels of formats before 2008.
MEASURED = dict(lp=1.0, low_lp=-1.8, hand=1.0, monster=2.3, token=0.0, set=1.2, faceup=0.8, lock=1.9, grave=0.6, tempo=2.0)
# Those formats have no hand traps, few negates on monsters, and "threat" (can attack for the win next turn) was too rare to
# measure. So these are guesses. They come on top of the card itself.
GUESSED = dict(negate=2.0, stop=1.2, handtrap=0.7, threat=2.0)
WEIGHTS = MEASURED | GUESSED
SLOPE = 0.21  # how fast an advantage of one card turns into wins
# Shown wherever a player sees a score: in the report and in the chat of a scene.
DRAFT = "Draft score, work in progress: a hint, not a verdict. Everybody here can improve it, see docs/score.md."


def cards_ahead(factors, weights=WEIGHTS):
    return sum(weights[k] * v for k, v in factors.items())


def points(outcome, weights=WEIGHTS):
    """-100 is lost, 0 is even, +100 is won. An outcome is (winner or None, factors)."""
    winner, factors = outcome
    if winner is not None:
        return {0: 100, 1: -100}.get(winner, 0)
    return 100 * math.tanh(SLOPE * cards_ahead(factors, weights) / 2)


def can_win(attackers, blockers, lp):
    """Would attacking with everything end the duel, if nobody uses an effect? Blockers are (value to beat, in attack)."""
    left = sorted(attackers)
    for wall, attack in sorted(blockers, reverse=True):
        hit = next((a for a in left if a > wall), None)
        if hit is None:
            return False
        left.remove(hit)
        lp -= (hit - wall) if attack else 0
    return sum(left) >= lp


def compare(duel, to_move):
    """Factors of the first player minus factors of the second."""
    lps, sides, fields = duel.lp(), [], []
    for p in (0, 1):
        zone = [c for c in duel.query(p, E.MZONE, stats=True) if c]
        fields.append(zone)
        pile = lambda loc: [c for c in duel.query(p, loc) if c]
        sides.append(side(lps[p], [(c[0], bool(c[1] & 0xA)) for c in zone], [(c[0], bool(c[1] & 0xA)) for c in pile(E.SZONE)],
                          [c[0] for c in pile(E.HAND)], [c[0] for c in pile(E.GRAVE)]))
    me, other = to_move, 1 - to_move
    walls = [(c[3], True) if c[1] & 0x3 else (c[4], False) for c in fields[other]]
    sides[me]["threat"] = int(can_win([c[3] for c in fields[me] if not c[1] & 0xA], walls, lps[other]))
    sides[me]["tempo"] = 1
    return {k: sides[0][k] - sides[1][k] for k in WEIGHTS}


def side(lp, monsters, spells, hand, grave):
    """Factors of one player. Monsters, Spells and Traps are (code, face-down)."""
    f = Counter(lp=min(lp, 8000) / 1000, low_lp=max(0, 2000 - lp) / 1000)
    cards = ignis.cards()

    def best(code, where):
        have = {what for w, what in roles(code) if w == where}
        return next((k for k in ("negate", "stop") if k in have), None)

    for code, down in monsters:
        if cards.get(code, {}).get("type", 0) & TOKEN:
            f["token"] += 1
            continue
        f["monster"] += 1
        if not down:
            if what := best(code, "field"):
                f[what] += 1
            f["lock"] += ("field", "lock") in roles(code)
    for code, down in spells:
        kind = cards.get(code, {}).get("type", 0)
        if down:
            f["set"] += 1
            if what := best(code, "set"):
                f[what] += 1
        elif kind & STAYS:
            f["faceup"] += 1
            if what := best(code, "field"):
                f[what] += 1
            f["lock"] += ("field", "lock") in roles(code)
    for code in hand:
        f["hand"] += 1
        have = {what for where, what in roles(code) if where == "hand"}
        f["handtrap"] += bool(have)
    f["grave"] = sum(("gy", "reuse") in roles(c) or ("gy", "negate") in roles(c) or ("gy", "stop") in roles(c) for c in grave)
    return f
