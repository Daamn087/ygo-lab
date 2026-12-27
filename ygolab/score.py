"""How good is each choice at one spot of a line, on average over the cards the opponent could hold?

The unknown cards of the opponent are replaced by random ones from an assumed decklist. For every such hand and every
legal choice, a tree search plays the rest of the turn for both sides. The result counts cards, not wins: see worth().
The search sees both hands, so both sides play a little too well. Every choice gets the same hands and the same luck.
"""
import math
import os
import random
import struct
from collections import Counter
from functools import cache
from itertools import combinations
from multiprocessing import get_context
from statistics import mean, stdev

from . import engine as E
from . import ignis
from .deck import Deck, code
from .line import Line, LineError, Option, Reader, Run
from .live import PROMPTS, Seat, sums
from .scene import SceneRun, script

LETHAL = 10
MANY = 40  # different selections of cards that are considered at once
LONG = 250  # decisions, then a playout is stopped
TOKEN = 0x4000
BIG = ignis.TYPE_EXTRA | 0x80  # Extra Deck and Ritual Monsters
PASS = struct.pack("<i", -1)


class Rejected(Exception):
    pass


class Node:
    __slots__ = ("player", "moves", "visits", "total", "children")

    def __init__(self, player, moves):
        self.player, self.moves = player, moves  # [(label, reply)]
        self.visits, self.total = [0] * len(moves), [0.0] * len(moves)
        self.children = {}


def worth(duel):
    """Cards of the first player minus cards of the second, 1 each. Big monsters 1.5, Tokens 0.3, 2000 LP are one card."""
    out = []
    for p, lp in enumerate(duel.lp()):
        total = lp / 2000
        for loc in (E.MZONE, E.SZONE, E.HAND):
            for card in filter(None, duel.query(p, loc)):
                kind = ignis.cards()[card[0]]["type"]
                total += 1 if loc != E.MZONE else 0.3 if kind & TOKEN else 1.5 if kind & BIG else 1
        out.append(total)
    return out[0] - out[1]


def squash(value):
    return 1 / (1 + math.exp(-value / 3))


def selections(options, sizes, fits, rng):
    """Different choices of cards. Copies in the same pile are the same choice."""
    same = lambda o: (o.code, o.con, o.loc, o.seq if o.loc in (E.MZONE, E.SZONE) else 0)
    total = sum(math.comb(len(options), k) for k in sizes)
    if total <= 3000:
        pool = (c for k in sizes for c in combinations(range(len(options)), k))
    else:
        pool = (tuple(sorted(rng.sample(range(len(options)), rng.choice(sizes)))) for _ in range(500))
    out = {}
    for c in pool:
        cards = [options[i] for i in c]
        if fits(cards):
            out.setdefault(tuple(sorted(map(same, cards))), c)
    out = list(out.values())
    return rng.sample(out, MANY) if len(out) > MANY else out


def moves(kind, options, extra, rng):
    """[(label, reply)] for a prompt."""
    number = lambda i: struct.pack("<i", i)
    if kind in ("idle", "battle", "chain"):
        out = {}
        for o in options:
            out.setdefault((o.verb, o.code, o.loc, o.text, o.seq if o.loc in (E.MZONE, E.SZONE) else 0), (str(o), o.reply))
        out = list(out.values()) + [(k, extra[k]) for k in ("battle", "main2", "end") if extra.get(k)]
        if kind == "chain" and not extra["forced"]:
            out.append(("pass", PASS))
        return out
    if kind == "yesno":
        text = ignis.name(extra["code"]) if extra.get("code") else extra.get("text", "")
        return [(f"yes {text}", number(1)), (f"no {text}", number(0))]
    if kind == "unselect":
        out = {(o.code, o.con, o.loc, o.seq): (f"pick {ignis.name(o.code)}", struct.pack("<ii", 1, i))
               for i, o in reversed(list(enumerate(options[: extra["selectable"]])))}
        return list(out.values()) + ([("done", PASS)] if extra["finish"] or not out else [])
    if kind == "card":
        low, high = max(extra["low"], 1), min(extra["high"], len(options))
        fits = lambda cards: True
        if "total" in extra:
            fits = lambda cards: sums(extra["must"] + cards, extra["total"], extra["at_least"])
            low, high = 0 if extra["must"] else 1, len(options)
        elif extra.get("tribute"):
            fits = lambda cards: sum(o.param or 1 for o in cards) >= extra["low"]
            low = 1
        out = [("pick " + "; ".join(sorted(f"{ignis.name(options[i].code)} {options[i].con}" for i in c)),
                struct.pack(f"<iI{len(c)}I", 0, len(c), *c)) for c in selections(options, range(low, high + 1), fits, rng)]
        return out or [("cancel", PASS)]
    if kind in ("option", "number"):
        return [(f"option {t}", number(i)) for i, t in enumerate(extra.get("texts") or options)]
    if kind in ("race", "attribute"):
        return [(f"announce {c}", struct.pack("<Q" if kind == "race" else "<I", sum(c))) for c in combinations(options, extra["count"])][:MANY]
    if kind == "position":
        return [(f"position {p}", number(p)) for p in options]
    if kind == "counter":
        left, taken = extra["count"], []
        for o in options:
            taken.append(min(left, o.param))
            left -= taken[-1]
        return [("counters", struct.pack(f"<{len(taken)}H", *taken))]
    if kind == "sort":
        return [("sort", b"\xff")]
    raise Rejected(kind)


class Playout(SceneRun):
    """Follows the line up to its 'spot' step. From then on `decider` decides for both players."""

    def __init__(self, line, scene, lua, decider, rng):
        super().__init__(line, scene, lua)
        self.spot = next(n for n, s in enumerate(line.steps) if s.verb == "spot")
        self.decider, self.rng = decider, rng
        self.reader = Seat(None, lambda kind, data: super(Playout, self).reply(data))
        self.end_turn = self.decisions = 0
        self.winner = None

    def value(self):
        """The rest of this turn, seen from the first player."""
        with self.open() as self.duel:
            while not self.done:
                status, prompt = self.duel.process(), None
                for msg, data in self.duel.messages():
                    if msg in PROMPTS:
                        prompt = msg, data
                    elif msg == 1:
                        raise Rejected
                    elif msg == 5:
                        self.winner, self.done = data[0], True
                    else:
                        self.handle(msg, Reader(data))
                if self.duel.errors:
                    raise LineError("script error: " + self.duel.errors[0])
                if status == E.END or self.end_turn and self.turn > self.end_turn:
                    break
                if status == E.AWAITING and not self.done:
                    self.decide(*prompt)
            if self.winner is not None:
                return {0: LETHAL, 1: -LETHAL}.get(self.winner, 0)
            return worth(self.duel)

    def decide(self, msg, data):
        if self.i <= self.spot:
            kind, player, options, extra = getattr(self, f"m{msg}")(Reader(data))
            if kind not in ("place", "position"):
                self.take_notes()
            if self.i <= self.spot:
                return self.answer(kind, player, options, **extra)
        kind, player, options, extra = getattr(self.reader, f"m{msg}")(Reader(data))
        if kind == "chain" and not options:
            return self.reply(PASS)
        if not self.end_turn:  # the choice that is measured
            if player:
                if kind != "chain":
                    raise LineError("after 'spot' the first player has to decide")
                return self.reply(PASS)
            self.end_turn = self.turn
        if kind == "place":
            if extra.get("choose"):
                zones = self.rng.sample(options, max(extra["count"], 1))
                return self.reply(b"".join(map(bytes, zones)))
            self.reader.table.me, self.reader.moving = player, self.moving
            return self.reader.place(options, extra["count"])
        self.decisions += 1
        if self.decisions > LONG:
            self.done = True
            return
        self.reply(self.decider(player, moves(kind, options, extra, self.rng)))


class Search:
    """Tree search for one hand and one first choice."""

    def __init__(self, line, scene, lua, first, rng):
        self.line, self.scene, self.lua, self.first, self.rng = line, scene, lua, first, rng
        self.root = None
        self.habits = {}  # (player, label): [times, total], how well a move did anywhere in the tree

    def habit(self, player, label):
        n, total = self.habits.get((player, label), (0, 0))
        return (total + 1.2) / (n + 2)  # a bit hopeful about new moves

    def choose(self, player, options):
        if self.path is None:  # the choice that is measured
            self.path = []
            return next(reply for label, reply in options if label == self.first)
        if len(options) == 1:
            return options[0][1]
        if self.inside:
            if self.node is None:
                self.node = Node(player, options)
                if self.path:
                    self.path[-1][0].children[self.path[-1][1]] = self.node
                else:
                    self.root = self.node
                self.inside = False
            node, options = self.node, self.node.moves
            log = math.log(sum(node.visits) + 2)
            best = lambda i: ((node.total[i] + self.habit(player, options[i][0])) / (node.visits[i] + 1)
                              + self.curious * math.sqrt(log / (node.visits[i] + 1)) + self.rng.random() * 1e-6)
            i = max(range(len(options)), key=best)
            self.path.append((node, i))
            self.node = node.children.get(i)
        else:
            weights = [math.exp((self.habit(player, label) - 0.5) / self.heat) for label, _ in options]
            i = self.rng.choices(range(len(options)), weights)[0]
        self.played.append((player, options[i][0]))
        return options[i][1]

    def once(self, curious, heat):
        self.path, self.node, self.inside, self.played = None, self.root, True, []
        self.curious, self.heat = curious, heat
        try:
            value = Playout(self.line, self.scene, self.lua, self.choose, self.rng).value()
        except Rejected:  # a selection that the engine does not take
            for node, i in self.path[-1:]:
                node.visits[i] += 5
                node.total[i] += 0
            return None
        mine = squash(value)
        for node, i in self.path:
            node.visits[i] += 1
            node.total[i] += 1 - mine if node.player else mine
        for player, label in set(self.played):
            n, total = self.habits.get((player, label), (0, 0))
            self.habits[player, label] = n + 1, total + (1 - mine if player else mine)
        return value

    def run(self, playouts):
        """Looks around first. Only the last quarter counts, when both sides play what worked best."""
        last = max(playouts // 4, 1)
        for _ in range(playouts - last):
            self.once(0.4, 0.15)
        values = [v for _ in range(last) if (v := self.once(0.03, 0.05)) is not None]
        if not values:
            raise LineError(f"no playout of {self.first!r} came to an end")
        return mean(values)


# hands

def assumed(line):
    if "opp_list" not in line.meta:
        raise LineError("the line needs 'opp_list: file', the decklist you assume for the opponent")
    return Deck(line.path.parent / line.meta["opp_list"])


def deal(line, scene, rng, real=False):
    """The same board, with other cards where the opponent's cards are unknown."""
    number, turn, lp, zones = scene
    mine, theirs = dict(zones[0]), dict(zones[1])
    pool = Counter({code(n): c for n, c in assumed(line).main.items()})
    known = [code(n) for n in line.cards("opp_known")]
    hand = [c[0] for c in theirs[E.HAND]]
    for c in known:
        if c not in hand:
            raise LineError(f"opp_known: {ignis.name(c)} is not in the opponent's hand when the scene starts")
        hand.remove(c)
    top = theirs[E.DECK][-1:]
    pool -= Counter(known + [c[0] for loc in theirs if loc not in (E.HAND, E.DECK, E.EXTRA) for c in theirs[loc] if c])
    if real:
        pool -= Counter(hand + [c[0] for c in top])
    rest = list(pool.elements())
    rng.shuffle(rest)
    if real:
        rest += [c[0] for c in top]
    else:
        hand = [rest.pop() for _ in hand]
    card = lambda c: (c, E.FACEDOWN_DEFENSE, [])
    theirs[E.HAND] = [card(c) for c in known + hand]
    theirs[E.DECK] = [card(c) for c in rest]
    if extra := assumed(line).extra:
        theirs[E.EXTRA] = [card(code(n)) for n in extra.elements()]
    mine[E.DECK] = rng.sample(mine[E.DECK], len(mine[E.DECK]))
    return number, turn, lp, [mine, theirs]


@cache
def prepared(path):
    line = Line(path)
    if not any(s.verb == "spot" for s in line.steps):
        raise LineError("the line needs a 'spot' step, directly before your choice")
    full = Run(line)
    try:
        full.play()
    except LineError:  # the line can stop at the spot, only the board before it matters
        if full.step:
            raise
    if not full.scene:
        raise LineError("the line needs a 'scene' step before the spot")
    return line, full.scene


def choices(path):
    line, scene = prepared(path)
    found = []

    def choose(player, options):
        found.extend(label for label, _ in options)
        raise StopIteration

    try:
        Playout(line, scene, script("score", scene, [], [])[0], choose, random.Random(0)).value()
    except StopIteration:
        return found
    raise LineError("the turn ends before you can choose anything")


def measure(job):
    """(hand number or None for the real hand, choice) -> value"""
    path, hand, choice, playouts = job
    line, scene = prepared(path)
    rng = random.Random(f"hand {hand}")
    scene = deal(line, scene, rng, real=hand is None)
    return Search(line, scene, script("score", scene, [], [])[0], choice, rng).run(playouts)


def table(path, hands=30, playouts=100, real=False):
    """{choice: [value per hand]}, with the hand from the game first if it is wanted."""
    options = choices(path)
    if len(options) < 2:
        raise LineError("there is only one legal choice")
    numbers = [None] * real + list(range(hands))
    jobs = [(path, h, o, playouts) for h in numbers for o in options]
    with get_context("spawn").Pool(os.cpu_count()) as pool:
        values = pool.map(measure, jobs, chunksize=1)
    return {o: values[n :: len(options)] for n, o in enumerate(options)}


def report(path, hands=30, playouts=100, real=False):
    values = table(path, hands, playouts, real)
    name = lambda o: o.removeprefix("activate ").partition(" @")[0]
    known = {o: v[0] for o, v in values.items()} if real else {}
    values = {o: v[real:] for o, v in values.items()}
    order = sorted(values, key=lambda o: -mean(values[o]))
    best = values[order[0]]
    out = [f"{hands} possible hands of the opponent. Score = your cards minus theirs after this turn",
           "", f"{'score':>6} {'best in':>8}  choice"]
    top = [max(v) for v in zip(*values.values())]
    for o in order:
        wins = mean(v >= t - 0.25 for v, t in zip(values[o], top))
        out.append(f"{mean(values[o]):+6.1f} {wins:8.0%}  {name(o)}" + (f"   (his real hand: {known[o]:+.1f})" if real else ""))
    gap = [a - b for a, b in zip(best, values[order[1]])]
    error = 2 * stdev(gap) / math.sqrt(len(gap)) if len(gap) > 1 else math.inf
    word = "too close to call" if mean(gap) < error or mean(gap) < 0.3 else "a small edge" if mean(gap) < 1 else "clearly better"
    out += ["", f"{name(order[0])} against {name(order[1])}: {word}, {mean(gap):+.1f} cards (+-{error:.1f})"]
    return "\n".join(out)
