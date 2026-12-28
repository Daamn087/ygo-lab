"""Plays a written combo line on the EDOPro engine.

The engine asks for every decision. A line answers with its next step, and anything the rules do not allow
stops the line with the list of legal choices. See docs/lines.md for the format.
"""
import struct
from collections import Counter
from pathlib import Path

from . import engine as E
from . import ignis, replay
from .deck import Deck, code

LOCS = {"deck": E.DECK, "hand": E.HAND, "field": E.MZONE, "set": E.SZONE, "gy": E.GRAVE, "banished": E.REMOVED,
        "extra": E.EXTRA, "material": E.OVERLAY}
LOC_NAMES = {v: k for k, v in LOCS.items()}
IDLE_VERBS = ("summon", "special", "reposition", "setmonster", "set", "activate")
CHECKS = ("expect", "cannot")
VERBS = IDLE_VERBS + CHECKS + ("pick", "yes", "no", "option", "zone", "position", "announce", "attack", "battle",
                               "main2", "end", "pass", "note", "scene", "spot")
FILLER = "Blue-Eyes White Dragon"


class LineError(Exception):
    pass


class Reader:
    def __init__(self, data):
        self.data, self.pos = data, 0

    def __call__(self, fmt):
        out = struct.unpack_from("<" + fmt, self.data, self.pos)
        self.pos += struct.calcsize("<" + fmt)
        return out[0] if len(out) == 1 else out


class Option:
    def __init__(self, verb, code, reply, con=0, loc=0, desc=None, seq=0, param=0):
        self.verb, self.code, self.reply, self.con, self.loc, self.seq, self.param = verb, code, reply, con, loc, seq, param
        self.text = ignis.describe(desc) if desc is not None else ""

    def __str__(self):
        place = LOC_NAMES.get(self.loc & 0x7F, "") if not self.loc & E.OVERLAY else "material"
        return f"{self.verb} {ignis.name(self.code)}" + (f" @{place}" if place else "") + (f" : {self.text}" if self.text else "")


class Step:
    def __init__(self, number, raw):
        self.number, self.raw = number, raw
        text = raw
        self.player = 0
        if text.startswith("opp:"):
            self.player, text = 1, text[4:].strip()
        self.verb, _, self.arg = text.partition(" ")
        self.arg = self.arg.strip()
        if self.verb not in VERBS:
            raise LineError(f"line {number}: unknown step {raw!r}")

    def items(self):
        return [a.strip() for a in self.arg.split(";") if a.strip()]


class Line:
    def __init__(self, path):
        self.path = Path(path)
        self.meta = {"title": self.path.stem, "deck": "../deck.txt"}
        self.steps = []
        steps = False
        for n, raw in enumerate(self.path.read_text().splitlines(), 1):
            text = raw.split("#", 1)[0].strip()
            if not text:
                continue
            if text == "steps:":
                steps = True
            elif steps:
                self.steps.append(Step(n, text))
            else:
                key, sep, value = text.partition(":")
                if not sep:
                    raise LineError(f"line {n}: expected 'key: value'")
                self.meta[key.strip()] = value.strip()
        if start := self.meta.get("start"):  # continue where another line ends
            base = Line(self.path.parent / start)
            self.meta = base.meta | {"drop": 0} | self.meta
            keep = len(base.steps) - int(self.meta.get("drop", 0))  # leave out the last steps of the start line
            self.steps = base.steps[:keep] + self.steps
        self.deck = Deck(self.path.parent / self.meta["deck"])

    def cards(self, key):
        return [c.strip() for c in self.meta.get(key, "").split(";") if c.strip()]


def matches(query, code, names):
    """names: every card of both decks, so a short name that fits two cards is an error, not a guess."""
    q = query.lower()
    name = ignis.name(code).lower()
    if q in (name, "*"):
        return True
    if q not in name:
        return False
    hits = {n for n in names if q in n}
    if len(hits) > 1:
        raise LineError(f"{query!r} fits several cards: {', '.join(sorted(hits))}")
    return True


class Run:
    def __init__(self, line, verbose=False, interrupt=None):
        """interrupt: (card, n), the opponent uses this hand trap at the n-th chance."""
        self.line, self.verbose, self.interrupt = line, verbose, interrupt
        self.chances, self.hit = 0, None
        self.log, self.responses, self.warnings = [], [], []
        self.i = 0
        self.turn = self.turn_player = 0
        self.summons = [0, 0]
        self.chain = 0
        self.queue = None  # cards still to choose in a one-by-one selection
        self.activations = []  # card codes, in order
        self.notes = []  # (activations before it, chain still open, text)
        self.scene = None  # (step, turn, LP, zones) where a scene starts
        self.options = {}
        if seed := line.meta.get("shuffle"):  # really shuffle, for games where a draw after a search matters
            self.options = dict(seed=(int(seed), 2, 3, 4), flags=E.FLAGS & ~E.PSEUDO_SHUFFLE)
        self.done = False
        self.decks = self._decks()
        self.names = {ignis.name(c).lower() for main, extra in self.decks for c in main + extra}

    # setup

    def _decks(self):
        deck = self.line.deck
        out = [self._stack(deck.main, deck.extra, self.line.cards("hand"), self.line.cards("draw"))]
        opp = self.line.cards("opp_hand")
        if self.interrupt:
            opp = [self.interrupt[0]] + opp[:4]
        opp += [FILLER] * (5 - len(opp))
        extra = Counter(self.line.cards("opp_extra"))
        main = Counter(opp) + Counter(self.line.cards("opp_deck"))
        main[FILLER] += max(0, 40 - main.total())
        out.append(self._stack(main, extra, opp, self.line.cards("opp_draw")))
        return out

    def _stack(self, main, extra, hand, draw):
        """Deck order for the engine: the last card is the top. Hand first, then the wanted draws."""
        if len(hand) > 5:
            raise LineError("a starting hand has at most 5 cards")
        full = {self._resolve(n, main): c for n, c in main.items()}
        left = Counter(full)
        hand = [self._resolve(n, main) for n in hand]
        draw = [self._resolve(n, main) for n in draw]
        for n in hand + draw:
            if not left[n]:
                raise LineError(f"not enough copies of {n} in the deck")
            left[n] -= 1
        rest = list(left.elements())
        if len(hand) < 5:
            # Unnamed hand cards must not help the line, so the line file has to say what they are.
            raise LineError(f"name all 5 cards of the starting hand, got {len(hand)}")
        order = rest + draw[::-1] + hand[::-1]
        return [code(n) for n in order], [code(n) for n in Counter(extra).elements()]

    @staticmethod
    def _resolve(query, pool):
        if query in pool:
            return query
        hits = [n for n in pool if query.lower() in n.lower()]
        if len(hits) != 1:
            raise LineError(f"{query!r} matches {hits or 'no card'} in the deck")
        return hits[0]

    # running

    def play(self):
        with self.open() as self.duel:
            try:
                self._play()
            except LineError:
                self.last_state = self.state(0)
                raise
        return self

    def open(self):
        return E.Duel(self.decks, **self.options)

    def _play(self):
        while not self.done:
            status = self.duel.process()
            prompt = None
            for msg, data in self.duel.messages():
                prompt = self.handle(msg, Reader(data)) or prompt
            if self.duel.errors:
                raise LineError("script error: " + self.duel.errors[0])
            if status == E.END:
                if self.i < len(self.line.steps):
                    self.fail("the duel ended")
                break
            if status == E.AWAITING:
                kind, player, options, extra = prompt
                self.answer(kind, player, options, **extra)
        self.final = [self.state(p) for p in (0, 1)]
        self.board, self.lp = replay.board(self.duel), self.duel.lp()

    def reply(self, data):
        self.responses.append(data)
        self.duel.respond(data)

    @property
    def step(self):
        return self.line.steps[self.i] if self.i < len(self.line.steps) else None

    def fail(self, why, options=()):
        s = self.step
        at = f"line {s.number} ({s.raw})" if s else "after the last step"
        text = f"{self.line.path.name}, {at}: {why}"
        if options:
            text += "\n  legal here:\n" + "\n".join(f"    {o}" for o in dict.fromkeys(map(str, options)))
        text += "\n  " + self.show(0).replace("\n", "\n  ")
        raise LineError(text)

    def say(self, text):
        self.log.append(text)
        if self.verbose:
            print(text)

    # state

    def state(self, p):
        q = lambda loc: [c for c in self.duel.query(p, loc) if c]
        return dict(
            field=[(ignis.name(c), [ignis.name(m) for m in mats]) for c, _, mats in q(E.MZONE)],
            set=[ignis.name(c) for c, pos, _ in q(E.SZONE) if pos & E.FACEDOWN],
            backrow=[ignis.name(c) for c, pos, _ in q(E.SZONE) if not pos & E.FACEDOWN],
            hand=[ignis.name(c) for c, _, _ in q(E.HAND)],
            gy=[ignis.name(c) for c, _, _ in q(E.GRAVE)],
            banished=[ignis.name(c) for c, _, _ in q(E.REMOVED)],
            deck=[ignis.name(c) for c, _, _ in q(E.DECK)],
        )

    def show(self, p):
        return show(self.state(p))

    def run_checks(self, kind, player, options):
        """Checks look at the board while nothing is resolving."""
        while self.step and self.step.verb in CHECKS + ("scene",):
            s = self.step
            if s.verb == "scene":
                if kind != "idle":
                    return  # wait for an open Main Phase
                if player:
                    self.fail("a scene starts in a Main Phase of the first player")
                self.scene = self.i + 1, self.turn, self.duel.lp(), [
                    {loc: self.duel.query(p, loc) for loc in LOCS.values() if loc != E.OVERLAY} for p in (0, 1)]
            elif s.verb == "cannot":
                if kind == "chain" and self.turn_player == s.player:
                    return  # on the own turn only the open board shows everything that is legal
                if player == s.player:
                    if any(self.fits(o, s.arg) for o in options):
                        self.fail("this is legal", options)
                elif kind == "chain":
                    return  # wait until that player is asked
                # the other player acts again, so this player had nothing legal at all
            else:
                where, _, wanted = s.arg.partition(":")
                self.check(s, where.split(), [w.strip() for w in wanted.split(";") if w.strip()])
            self.i += 1
            self.take_notes()

    def take_notes(self):
        while self.step and self.step.verb in ("note", "spot"):
            if self.step.verb == "spot":  # only for ./lab score
                self.i += 1
                continue
            self.notes.append((len(self.activations), bool(self.chain), self.step.arg))
            self.say(f"-- {self.step.arg}")
            self.i += 1

    def check(self, s, where, wanted):
        st = self.state(s.player)
        zone = where[0]
        if zone == "summons":
            if self.summons[s.player] != int(where[1]):
                self.fail(f"{self.summons[s.player]} summons this turn")
            return
        have = st[zone] if zone != "field" else [n for n, _ in st["field"]]
        left = list(have)
        for w in wanted:
            hit = next((n for n in left if w.lower() == n.lower()), None) or next((n for n in left if w.lower() in n.lower()), None)
            if hit is None:
                self.fail(f"{w} is not there, {zone} is {have}")
            left.remove(hit)
        if left and "has" not in where:
            self.fail(f"{zone} also has {left}")

    # decisions

    def fits(self, option, text):
        """text: 'verb name @place : effect text or number'."""
        verb, _, arg = text.partition(" ")
        if option.verb != verb:
            return False
        arg, _, effect = arg.partition(" : ")
        name, _, place = arg.partition("@")
        if place and not self.at(option, place.strip()):
            return False
        if not matches(name.strip(), option.code, self.names):
            return False
        return not effect or effect.strip().lower() in option.text.lower()

    @staticmethod
    def at(option, place):
        if place == "opp":
            return option.con == 1
        if place == "mine":
            return option.con == 0
        want = LOCS.get(place)
        if want is None:
            raise LineError(f"unknown place @{place}")
        return bool(option.loc & E.OVERLAY) if want == E.OVERLAY else option.loc & 0x7F == want and not option.loc & E.OVERLAY

    def choose(self, options, forced=False):
        """The option the next step asks for, if it is one of these."""
        s = self.step
        if not s:
            return None
        hits = [o for o in options if self.fits(o, f"{s.verb} {s.arg}")]
        if not hits:
            return None
        texts = {(o.code, o.text) for o in hits}
        if len(texts) > 1:
            self.fail("fits several choices, add ' : effect text'", hits)
        self.i += 1
        return hits[0]

    def next_pick(self, player):
        s = self.step
        if s and s.verb == "pick" and s.player == player:
            self.i += 1
            return s.items()
        return None

    def select(self, names, options):
        left, out = list(options), []
        for n in names:
            name, _, place = n.partition("@")
            hit = next((o for o in left if (not place or self.at(o, place.strip())) and matches(name.strip(), o.code, self.names)), None)
            if not hit:
                self.i -= 1
                self.fail(f"cannot choose {n}", left)
            left.remove(hit)
            out.append(options.index(hit))
        return out

    def answer(self, kind, player, options, **k):
        if kind not in ("place", "position"):  # these come before a card counts as activated or Summoned
            self.take_notes()
        if not self.chain and kind in ("idle", "battle", "chain"):
            self.run_checks(kind, player, options)
            if not self.step:
                self.done = True
                return
        s = self.step
        if kind != "unselect":
            self.queue = None
        getattr(self, "on_" + kind)(player, options, s, **k)

    def on_idle(self, player, options, s, end=None, battle=None, main2=None):
        if s.player == player:
            special = {"end": end, "battle": battle, "main2": main2}
            if s.verb in special:
                if special[s.verb] is None:
                    self.fail("not possible now", options)
                self.i += 1
                return self.reply(special[s.verb])
            o = self.choose(options)
            if not o:
                self.fail("not legal here", options)
            return self.reply(o.reply)
        if player == 0:
            self.fail("it is still your turn, add 'end'", options)
        self.reply(end)  # the opponent has nothing written down and passes the turn

    on_battle = on_idle

    def on_chain(self, player, options, s, forced=False):
        if player == 1 and self.interrupt and not self.hit:
            trap = next((o for o in options if ignis.name(o.code) == self.interrupt[0]), None)
            if trap:
                self.chances += 1
                if self.chances == self.interrupt[1]:
                    self.hit = self.log[-1].strip()
                    return self.reply(trap.reply)
        if s and s.player == player and s.verb == "activate":
            o = self.choose(options)
            if o:
                return self.reply(o.reply)
        if s and s.player == player and s.verb == "pass" and options:
            self.i += 1
        elif forced:
            if len(options) > 1:
                self.fail("a mandatory effect has to be chosen", options)
            return self.reply(options[0].reply)
        elif options and player == 0 and self.verbose:
            self.say("   (not used: " + "; ".join(dict.fromkeys(ignis.name(o.code) for o in options)) + ")")
        self.reply(struct.pack("<i", -1))

    def on_yesno(self, player, options, s, text="", code=0):
        if s and s.player == player:
            if s.verb in ("yes", "no"):
                self.i += 1
                return self.reply(struct.pack("<i", s.verb == "yes"))
            if code and s.verb == "activate" and self.fits(Option("activate", code, b""), "activate " + s.arg.partition(" : ")[0].partition("@")[0].strip()):
                self.i += 1
                return self.reply(struct.pack("<i", 1))
        if code:  # an optional effect that the line does not use
            if self.verbose:
                self.say(f"   (not used: {ignis.name(code)})")
            return self.reply(struct.pack("<i", 0))
        self.fail(f"answer yes or no: {text}")

    def on_option(self, player, options, s):
        if len(options) == 1 and not (s and s.verb == "option"):
            return self.reply(struct.pack("<i", 0))
        if s and s.verb == "option" and s.player == player:
            hits = [n for n, t in enumerate(options) if s.arg.lower() in t.lower()]
            if len(hits) == 1:
                self.i += 1
                return self.reply(struct.pack("<i", hits[0]))
        self.fail("choose with 'option <text>'", options)

    def on_card(self, player, options, s, low=1, high=1):
        names = self.next_pick(player)
        if names is None and player == 1 and self.hit:  # a hand trap targets what was just used
            chosen = [next((n for n, o in enumerate(options) if o.code == self.last), 0)]
        elif names is None:
            same = len({(o.code, o.con, o.loc) for o in options}) == 1
            if low == high and (low == len(options) or same):
                chosen = list(range(low))
            else:
                self.fail(f"choose {low} to {high} with 'pick A; B'", options)
        else:
            chosen = self.select(names, options)
        if not low <= len(chosen) <= high:
            self.i -= 1
            self.fail(f"choose {low} to {high} cards", options)
        self.reply(struct.pack(f"<iI{len(chosen)}I", 0, len(chosen), *chosen))

    def on_unselect(self, player, options, s, finish=False, cancel=False, selectable=0):
        if self.queue is None:
            self.queue = self.next_pick(player)
            if self.queue is None:
                if selectable == 1 and not finish:
                    return self.reply(struct.pack("<ii", 1, 0))
                self.fail("choose with 'pick A; B'", options)
        if not self.queue:
            if not finish:
                self.fail("more cards are needed", options)
            self.queue = None
            return self.reply(struct.pack("<i", -1))
        idx = self.select([self.queue.pop(0)], options[:selectable])[0]
        self.reply(struct.pack("<ii", 1, idx))

    def on_place(self, player, options, s, code=0, count=1):
        want = None
        if s and s.verb == "zone" and s.player == player:
            self.i += 1
            want = s.arg
        out = b""
        order = {o: n for n, o in enumerate((2, 1, 3, 0, 4, 5, 6, 7))}
        link = ignis.cards().get(self.moving, {}).get("type", 0) & ignis.TYPE_LINK
        key = lambda z: (z[0] != player, z[1] == E.MZONE and link and z[2] < 5, order[z[2]])
        for _ in range(count):
            free = sorted((z for z in options), key=key)
            if want:
                free = [z for z in free if (("emz" if z[2] == 5 else "emz2") if z[1] == E.MZONE and z[2] > 4 else str(z[2] + 1)) == want]
            if not free:
                self.fail("no such free zone", options)
            options.remove(free[0])
            out += bytes(free[0])
        self.reply(out)

    def on_position(self, player, options, s, code=0):
        pos = options[0]
        if s and s.verb == "position" and s.player == player:
            self.i += 1
            pos = {"attack": 1, "defense": 4, "facedown": 8}[s.arg]
            if pos not in options:
                self.fail("position not possible")
        self.reply(struct.pack("<i", pos))

    def on_sort(self, player, options, s):
        self.reply(b"\xff")

    def on_announce(self, player, options, s, what=""):
        if not (s and s.verb == "announce" and s.player == player):
            self.fail(f"announce a {what}", options)
        self.i += 1
        if what == "card":
            return self.reply(struct.pack("<I", code(s.arg)))
        if what == "number":
            return self.reply(struct.pack("<i", options.index(int(s.arg))))
        self.reply(struct.pack("<Q" if what == "race" else "<I", int(s.arg, 0)))

    # engine messages

    moving = last = 0

    def handle(self, msg, r):
        f = getattr(self, f"m{msg}", None)
        return f(r) if f else None

    @staticmethod
    def loc(r):
        return r("BBII")  # controller, location, sequence, position

    def m1(self, r):  # MSG_RETRY
        self.fail("the engine rejected the choice")

    def m10(self, r):  # MSG_SELECT_BATTLECMD
        p = r("B")
        opts = []
        for n in range(r("I")):
            c, con, loc, seq, desc, _ = r("IBBIQB")
            opts.append(Option("activate", c, struct.pack("<HH", 0, n), con, loc, desc, seq))
        for n in range(r("I")):
            c, con, loc, seq, _ = r("IBBBB")
            opts.append(Option("attack", c, struct.pack("<HH", 1, n), con, loc, seq=seq))
        m2, ep = r("BB")
        return "battle", p, opts, dict(end=struct.pack("<HH", 3, 0) if ep else None, main2=struct.pack("<HH", 2, 0) if m2 else None)

    def m11(self, r):  # MSG_SELECT_IDLECMD
        p = r("B")
        opts = []
        for t, verb in enumerate(("summon", "special", "reposition", "setmonster", "set")):
            for n in range(r("I")):
                c, con, loc, seq = r("IBBB" if t == 2 else "IBBI")
                opts.append(Option(verb, c, struct.pack("<HH", t, n), con, loc, seq=seq))
        for n in range(r("I")):
            c, con, loc, seq, desc, _ = r("IBBIQB")
            opts.append(Option("activate", c, struct.pack("<HH", 5, n), con, loc, desc, seq))
        bp, ep, _ = r("BBB")
        return "idle", p, opts, dict(end=struct.pack("<HH", 7, 0) if ep else None, battle=struct.pack("<HH", 6, 0) if bp else None)

    def m12(self, r):  # MSG_SELECT_EFFECTYN
        p, c = r("BI")
        self.loc(r)
        return "yesno", p, [], dict(code=c)

    def m13(self, r):  # MSG_SELECT_YESNO
        p, desc = r("BQ")
        return "yesno", p, [], dict(text=ignis.describe(desc))

    def m14(self, r):  # MSG_SELECT_OPTION
        p, n = r("BB")
        return "option", p, [ignis.describe(r("Q")) for _ in range(n)], {}

    def _cards(self, r, n, param=False):
        out = []
        for _ in range(n):
            c = r("I")
            con, loc, seq, _ = self.loc(r)
            out.append(Option("pick", c, b"", con, loc, seq=seq, param=r("I") if param else 0))
        return out

    def m15(self, r):  # MSG_SELECT_CARD
        p, _, low, high, n = r("BBIII")
        return "card", p, self._cards(r, n), dict(low=low, high=high)

    def m16(self, r):  # MSG_SELECT_CHAIN
        p, _, forced, _, _, n = r("BBBIII")
        opts = []
        for i in range(n):
            c = r("I")
            con, loc, seq, _ = self.loc(r)
            desc, _ = r("QB")
            opts.append(Option("activate", c, struct.pack("<i", i), con, loc, desc, seq))
        return "chain", p, opts, dict(forced=bool(forced))

    def m18(self, r):  # MSG_SELECT_PLACE
        p, count, flag = r("BBI")
        zones = []
        for bit in range(32):
            if flag >> bit & 1:
                continue
            seq, side = bit % 16, bit // 16
            loc = E.MZONE if seq < 8 else E.SZONE
            seq %= 8
            if loc == E.MZONE and seq > 6:
                continue
            zones.append((p ^ side, loc, seq))
        return "place", p, zones, dict(count=count)

    m24 = m18  # MSG_SELECT_DISFIELD

    def m19(self, r):  # MSG_SELECT_POSITION
        p, c, positions = r("BIB")
        return "position", p, [b for b in (1, 2, 4, 8) if positions & b], dict(code=c)

    def m20(self, r):  # MSG_SELECT_TRIBUTE
        p, _, low, high, n = r("BBIII")
        opts = []
        for _ in range(n):
            c, con, loc, seq, param = r("IBBIB")
            opts.append(Option("pick", c, b"", con, loc, seq=seq, param=param))
        return "card", p, opts, dict(low=low, high=high)

    def m21(self, r):  # MSG_SORT_CHAIN
        return "sort", r("B"), [], {}

    m25 = m21  # MSG_SORT_CARD

    def m23(self, r):  # MSG_SELECT_SUM
        p, _, _, low, high, must = r("BBIIII")
        self._cards(r, must, True)
        opts = self._cards(r, r("I"), True)
        return "card", p, opts, dict(low=max(low, 1), high=high or len(opts))

    def m26(self, r):  # MSG_SELECT_UNSELECT_CARD
        p, finish, cancel, _, _, n = r("BBBIII")
        opts = self._cards(r, n)
        opts += self._cards(r, r("I"))
        return "unselect", p, opts, dict(finish=bool(finish), cancel=bool(cancel), selectable=n)

    def m140(self, r):  # MSG_ANNOUNCE_RACE
        return "announce", r("B"), [], dict(what="race")

    def m141(self, r):  # MSG_ANNOUNCE_ATTRIB
        return "announce", r("B"), [], dict(what="attribute")

    def m142(self, r):  # MSG_ANNOUNCE_CARD
        return "announce", r("B"), [], dict(what="card")

    def m143(self, r):  # MSG_ANNOUNCE_NUMBER
        p, n = r("BB")
        return "announce", p, [r("Q") for _ in range(n)], dict(what="number")

    def m3(self, r):  # MSG_HINT is 2, MSG_WAITING is 3
        return None

    def m2(self, r):  # MSG_HINT: 3 = card that is about to be placed
        kind, _, value = r("BBQ")
        if kind == 3:
            self.moving = value & 0xFFFFFFFF

    def m5(self, r):  # MSG_WIN
        self.say(f"Player {r('B')} wins")

    def m40(self, r):  # MSG_NEW_TURN
        self.turn += 1
        self.summons = [0, 0]
        self.turn_player = r("B")
        self.say(f"== Turn {self.turn}, {'opponent' if self.turn_player else 'you'}")

    def m50(self, r):  # MSG_MOVE
        c = r("I")
        (pc, pl, _, _), (nc, nl, _, npos), reason = self.loc(r), self.loc(r), r("I")
        who = "" if nc == 0 else "opponent: "
        name = ignis.name(c)
        if pl & E.OVERLAY and nl == E.GRAVE:
            self.say(f"   {who}detach {name}")
        elif nl == E.HAND and pl != E.HAND:
            self.say(f"   {who}{'add' if pl in (E.DECK, E.GRAVE, E.REMOVED) else 'return'} {name} {'from ' + LOC_NAMES[pl] if pl in LOC_NAMES else ''}")
        elif nl == E.SZONE and npos & E.FACEDOWN:
            self.say(f"   {who}Set {name} from {LOC_NAMES[pl]}")
        elif nl in (E.DECK, E.EXTRA) and pl and pl != nl:
            self.say(f"   {who}{name} goes back to the {LOC_NAMES[nl]}")
        elif nl in (E.GRAVE, E.REMOVED) and pl and not pl & E.OVERLAY:
            self.say(f"   {who}{name} {LOC_NAMES[pl]} -> {LOC_NAMES[nl]}")

    def _summon(self, r, kind):
        c = r("I")
        con = self.loc(r)[0]
        if con == 0:
            self.last = c
        self.summons[con] += 1
        self.say(f"{'opponent: ' if con else ''}[{self.summons[con]}] {kind} {ignis.name(c)}")

    def m60(self, r):  # MSG_SUMMONING
        self._summon(r, "Normal Summon")

    def m62(self, r):  # MSG_SPSUMMONING
        self._summon(r, "Special Summon")

    def m64(self, r):  # MSG_FLIPSUMMONING
        self._summon(r, "Flip Summon")

    def m70(self, r):  # MSG_CHAINING
        c = r("I")
        self.loc(r)
        con, _, _, desc, n = r("BBIQI")
        self.chain = n
        self.activations.append(c)
        if con == 0:
            self.last = c
        self.say(f"{'opponent: ' if con else ''}CL{n} {ignis.name(c)}: {ignis.describe(desc)}")

    def m74(self, r):  # MSG_CHAIN_END
        self.chain = 0

    def m75(self, r):  # MSG_CHAIN_NEGATED
        self.say(f"   CL{r('B')} activation negated")

    def m76(self, r):  # MSG_CHAIN_DISABLED
        self.say(f"   CL{r('B')} effect negated")

    def m110(self, r):  # MSG_ATTACK
        self.say("attack declared")

    def m120(self, r):  # MSG_MISSED_EFFECT
        self.loc(r)
        text = f"{ignis.name(r('I'))} missed the timing"
        self.warnings.append(text)
        self.say("   ! " + text)


def interruptions(line, card):
    """The line against one hand trap at every point where it can be used: (point, stopped at, board)."""
    from . import carddb

    c = carddb.search_name(card)
    if len(c) != 1:
        raise LineError(f"{card!r} fits {len(c)} cards")
    n = 0
    while True:
        n += 1
        run = Run(line, interrupt=(c[0]["name"], n))
        stopped = None
        try:
            run.play()
            board = run.final[0]
        except LineError:
            board = run.last_state
            stopped = run.step.raw if run.step else "the last check"
        if not run.hit:
            return
        yield run.hit, stopped, board, run.summons[0]


def show(st):
    mon = [n + (f" (materials: {', '.join(m)})" if m else "") for n, m in st["field"]]
    rows = [("Field", mon), ("Set", st["set"]), ("Face-up Spells/Traps", st["backrow"]), ("Hand", st["hand"]),
            ("GY", st["gy"]), ("Banished", st["banished"])]
    return "\n".join(f"{k}: {'; '.join(v)}" for k, v in rows if v or k in ("Field", "Set"))
