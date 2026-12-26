"""Play a live EDOPro duel as a normal network player. See docs/duel.md.

Seat answers the prompts of one duel and knows nothing about sockets. serve() runs it in the background, and
the `lab duel` commands talk to it.
"""
import json
import random
import select
import socket
import struct
import subprocess
import sys
import time
from itertools import product
from pathlib import Path

from . import engine as E
from . import ignis
from .deck import Deck, code
from .line import LOC_NAMES, LineError, Option, Reader, Run
from .paths import DATA, ROOT
from .replay import CLIENT
from .table import POSITIONS, Table

DUELS = DATA / "duels"
CONTROL = DUELS / "duel.sock"
PORT = 7911

# client to server
RESPONSE, UPDATE_DECK, HAND_RESULT, TP_RESULT, PLAYER_INFO, JOIN_GAME = 0x1, 0x2, 0x3, 0x4, 0x10, 0x12
SURRENDER, TIME_CONFIRM, CHAT, READY, REMATCH_ANSWER = 0x14, 0x15, 0x16, 0x22, 0xF0
PROMPTS = {10, 11, 12, 13, 14, 15, 16, 18, 19, 20, 21, 22, 23, 24, 25, 26, 132, 140, 141, 142, 143}
DECK_ERRORS = {1: "banlist", 2: "OCG only", 3: "TCG only", 4: "unknown card", 5: "more than 3 copies", 6: "Main Deck size",
               7: "Extra Deck size", 8: "Side Deck size", 9: "forbidden card type", 10: "unofficial card", 11: "size"}


def utf16(text, chars):
    return text[: chars - 1].encode("utf-16-le").ljust(chars * 2, b"\0")


def text16(data):
    return data.decode("utf-16-le", "replace").split("\0")[0]


def sums(options, wanted, at_least):
    """Do the values of these cards fit? A card can have two values, for example two Levels."""
    values = [{v for v in (o.param & 0xFFFF, o.param >> 16) if v} or {0} for o in options]
    totals = [sum(c) for c in product(*values)]
    if not at_least:
        return wanted in totals
    lowest = min((min(v) for v in values), default=0)
    return any(t >= wanted and t - lowest < wanted for t in totals)


class Seat(Run):
    """Reads prompts like a combo line does, but answers with steps that arrive during the duel."""

    def __init__(self, deck, send, name="Fred", first=True):
        self.deck, self.send, self.name, self.first = deck, send, name, first
        self.table = Table()
        self.prompt = None  # (kind, options, extra)
        self.plan, self.queue = [], None
        self.disturbed = False  # the opponent did something since the plan was made
        self.hint = ""
        self.names = set()
        self.over = False
        self.replay = None
        self.seconds = None

    say = property(lambda self: self.table.say)

    # network

    def join(self, password=""):
        self.send(PLAYER_INFO, utf16(self.name, 20))
        self.send(JOIN_GAME, struct.pack("<HxxI", CLIENT & 0xFFFF, 0) + utf16(password, 20) + struct.pack("<I", CLIENT))

    def send_deck(self):
        parts = [[code(n) for n in part.elements()] for part in (self.deck.main, self.deck.extra, self.deck.side)]
        cards = parts[0] + parts[1] + parts[2]
        self.send(UPDATE_DECK, struct.pack(f"<II{len(cards)}I", len(parts[0]) + len(parts[1]), len(parts[2]), *cards))

    def packet(self, kind, data):
        if kind == 0x1:
            self.message(data[0], data[1:])
        elif kind == 0x2:
            text = self.error(data)
            self.say("ERROR " + text)
            if data[0] == 2:  # the host has to open a room with other rules, so tell them there
                self.send(CHAT, text[:255].encode("utf-16-le") + b"\0\0")
            else:
                self.over = True
        elif kind == 0x3:  # rock paper scissors
            self.send(HAND_RESULT, bytes([random.randint(1, 3)]))
        elif kind == 0x4:
            self.send(TP_RESULT, bytes([self.first]))
        elif kind == 0x7:  # next duel of a match
            self.send_deck()
        elif kind == 0x12:
            limit = struct.unpack_from("<H", data, 18)[0]
            self.say(f"joined the room, time limit: {limit or 'none'}")
            self.send_deck()
        elif kind == 0x13:
            if data[0] & 0xF == 7:
                self.say("ERROR the room is full, I am only a spectator")
            else:
                self.send(READY)
        elif kind == 0x16:
            self.over = True
        elif kind == 0x18:
            player, self.seconds = struct.unpack_from("<BxH", data)
            if player == self.table.me:
                self.send(TIME_CONFIRM)
        elif kind == 0x30:
            self.replay = data
        elif kind == 0xF1:
            self.ask("rematch", [], {})
        elif kind == 0xF3 and data[0] == 0:
            name, text = text16(data[2:42]), text16(data[42:])
            if name != self.name:
                self.say(f'{name} writes: "{text}"')

    def error(self, data):
        kind = data[0]
        if kind == 2:
            why, *_, card = struct.unpack_from("<5I", data, 4)
            return f"deck not accepted: {DECK_ERRORS.get(why, why)}{', ' + ignis.name(card) if card else ''}"
        if kind == 1:
            return "cannot join: " + {1: "wrong password", 2: "refused"}.get(data[4], "no such room")
        if kind == 5:
            return f"EDOPro is version {data[4]}.{data[5]} with core {data[6]}.{data[7]}, this client is made for {CLIENT & 0xFF}.{CLIENT >> 8 & 0xFF} with core {E.VERSION[0]}.{E.VERSION[1]}"
        return f"error {kind}"

    # duel

    def message(self, msg, data):
        if msg == 1:
            self.say("ERROR EDOPro rejected my last answer")
        elif msg == 2:
            kind, _, value = struct.unpack("<BBQ", data[:10])
            if kind == 3:
                self.moving, self.hint = value & 0xFFFFFFFF, ignis.describe(value)
            elif kind in (4, 8):
                self.say(f"   declared: {ignis.name(value) if kind == 8 else ignis.describe(value)}")
        elif msg in PROMPTS:
            kind, _, options, extra = getattr(self, f"m{msg}")(Reader(data))
            self.ask(kind, options, extra)
        else:
            if msg == 70 and data[14] != self.table.me:
                self.disturbed = True
            self.table.handle(msg, data)

    def ask(self, kind, options, extra):
        for o in options:
            if isinstance(o, Option) and not o.code and (card := self.table.at(o.con, o.loc, o.seq)):
                o.code = card.code  # EDOPro leaves out the names of the opponent's cards, even face-up ones
        self.names = {ignis.name(o.code).lower() for o in options if isinstance(o, Option)}
        self.prompt = kind, options, extra
        self.run()

    def reply(self, data):
        self.prompt = None
        self.hint = ""
        self.send(RESPONSE, data)

    def do(self, steps):
        self.plan, self.disturbed, self.queue = list(steps), False, None
        self.run()

    def run(self):
        """Answer the open prompt from the plan. Anything unexpected drops the plan, so that the player decides."""
        if not self.prompt:
            return
        kind, options, extra = self.prompt
        if self.queue == []:  # 'pick A; B' names the whole selection
            self.queue = None
            if kind == "unselect" and extra["finish"]:
                return self.reply(struct.pack("<i", -1))
        if self.automatic(kind, options, extra):
            return
        if not self.plan and not self.queue:
            return
        try:
            if self.disturbed:
                raise LineError("the opponent did something")
            if self.queue:
                return self.unselect(options, extra)
            if self.answer(kind, options, extra):
                return
            if kind == "chain" and not extra["forced"] and self.table.turn_player == self.table.me and self.plan[0] != "pass":
                self.say("   (not used: " + "; ".join(dict.fromkeys(ignis.name(o.code) for o in options)) + ")")
                return self.reply(struct.pack("<i", -1))
            raise LineError(f"{self.plan[0]!r} does not fit here")
        except (LineError, ValueError, IndexError) as e:
            self.say(f"STOPPED: {e}. Not played: {self.plan + [f'pick {q}' for q in self.queue or []]}")
            self.plan, self.queue = [], None

    def wants(self, verb):
        return bool(self.plan) and self.plan[0].split(" ")[0] == verb

    def automatic(self, kind, options, extra):
        """Prompts without a real decision."""
        if kind == "chain" and not options:
            self.reply(struct.pack("<i", -1))
        elif kind == "option" and len(options) == 1 and not self.wants("option"):
            self.reply(struct.pack("<i", 0))
        elif kind == "position" and (len(options) == 1 or self.plan and not self.wants("position")):
            self.reply(struct.pack("<i", options[0]))
        elif kind == "place" and not extra.get("choose") and not self.wants("zone"):
            self.place(options, extra["count"])
        elif kind == "sort" and not self.wants("order"):
            self.reply(b"\xff")
        elif kind == "card" and self.obvious(options, extra) and not self.wants("pick"):
            self.pick(range(extra["low"]))
        else:
            return False
        return True

    @staticmethod
    def obvious(options, extra):
        """All cards have to be chosen, or they are copies in the same pile."""
        if extra["low"] != extra["high"] or extra.get("cancel") or "total" in extra or extra.get("tribute"):
            return False
        copies = len({(o.code, o.con, o.loc) for o in options}) == 1 and options[0].code and options[0].loc in (E.DECK, E.HAND, E.GRAVE, E.EXTRA)
        return extra["low"] == len(options) or bool(copies)

    def pick(self, indexes):
        indexes = list(indexes)
        self.reply(struct.pack(f"<iI{len(indexes)}I", 0, len(indexes), *indexes))

    def place(self, zones, count, want=()):
        order = (2, 1, 3, 0, 4, 5, 6, 7)
        link = ignis.cards().get(self.moving, {}).get("type", 0) & ignis.TYPE_LINK
        key = lambda z: (z[0] != self.table.me, z[1] == E.MZONE and link and z[2] < 5, order.index(z[2]))
        chosen = []
        for n in range(max(count, 1)):
            free = sorted((z for z in zones if z not in chosen), key=key)
            if n < len(want):
                free = [z for z in free if self.zone(z) == want[n]]
            if not free:
                raise LineError("no such free zone")
            chosen.append(free[0])
        self.reply(b"".join(map(bytes, chosen)))

    def zone(self, z):
        con, loc, seq = z
        name = ("emz" if seq == 5 else "emz2") if loc == E.MZONE and seq > 4 else str(seq + 1)
        return ("opp " if con != self.table.me else "") + ("st " if loc == E.SZONE else "") + name

    @staticmethod
    def index(text, options):
        n = int(text) - 1
        if not 0 <= n < len(options):
            raise LineError(f"there is no choice {text}")
        return n

    def find(self, names, options):
        """Indexes of the cards in 'A; B'. A number is the n-th choice."""
        out = []
        for n in names:
            if n.isdigit():
                out.append(self.index(n, options))
                continue
            name, _, place = n.partition("@")
            hits = [i for i, o in enumerate(options) if i not in out and self.fits(o, f"{o.verb} {name.strip()}" + (f" @{place.strip()}" if place else ""))]
            if not hits:
                raise LineError(f"cannot choose {n!r}")
            out.append(hits[0])
        if len(set(out)) != len(out):
            raise LineError("the same card twice")
        return out

    def at(self, option, place):
        if place in ("opp", "mine"):
            return (option.con == self.table.me) == (place == "mine")
        return Run.at(option, place)

    def unselect(self, options, extra):
        i = self.find([self.queue[0]], options[: extra["selectable"]])[0]
        self.queue.pop(0)
        self.reply(struct.pack("<ii", 1, i))

    def answer(self, kind, options, extra):
        """Plays the next step of the plan if it belongs to this prompt."""
        step = self.plan[0]
        verb, _, arg = step.partition(" ")
        arg = arg.strip()
        items = [a.strip() for a in arg.split(";") if a.strip()]
        reply = None

        if kind in ("idle", "battle", "chain"):
            if verb.isdigit():
                reply = options[self.index(verb, options)].reply
            elif verb in ("end", "battle", "main2"):
                reply = extra.get(verb)
            elif verb == "pass" and kind == "chain" and not extra["forced"]:
                reply = struct.pack("<i", -1)
            else:
                hits = [o for o in options if o.verb == verb and self.fits(o, step)]
                if len({(o.code, o.loc, o.text) for o in hits}) > 1:
                    raise LineError(f"{step!r} fits several choices, use the number")
                reply = hits[0].reply if hits else None
        elif kind == "yesno":
            c = extra.get("code")
            if verb in ("yes", "no"):
                reply = struct.pack("<i", verb == "yes")
            elif c and verb == "activate":
                self.names = {ignis.name(c).lower()}
                name = arg.partition(" : ")[0].partition("@")[0].strip()
                reply = struct.pack("<i", 1) if self.fits(Option("activate", c, b""), f"activate {name}") else None
        elif kind == "rematch" and verb in ("yes", "no"):
            self.plan.pop(0)
            self.prompt = None
            self.send(REMATCH_ANSWER, bytes([verb == "yes"]))
            return True
        elif kind in ("option", "number", "race", "attribute") and verb in ("option", "announce") or verb.isdigit() and kind in ("option", "number", "race", "attribute"):
            texts = [t.lower() for t in (options if kind == "option" else extra["texts"])]
            chosen = []
            for item in [verb] if verb.isdigit() else items:
                hits = [i for i, t in enumerate(texts) if item.lower() == t] or [i for i, t in enumerate(texts) if item.lower() in t]
                if kind == "option" and item.isdigit() or verb.isdigit():
                    hits = [self.index(item, options)]
                if len(hits) != 1:
                    raise LineError(f"{item!r} fits {len(hits)} choices")
                chosen += hits
            if len(set(chosen)) != extra.get("count", 1):
                raise LineError(f"choose {extra.get('count', 1)}")
            if kind in ("option", "number"):
                reply = struct.pack("<i", chosen[0])
            else:
                reply = struct.pack("<Q" if kind == "race" else "<I", sum(options[i] for i in chosen))
        elif kind == "name" and verb == "announce":
            reply = struct.pack("<I", code(arg))
        elif kind == "card" and (verb == "pick" or verb.isdigit()):
            chosen = self.find([verb] if verb.isdigit() else items, options)
            cards = [options[i] for i in chosen]
            if "total" in extra:
                if not sums(extra["must"] + cards, extra["total"], extra["at_least"]):
                    raise LineError(f"these cards do not add up to {extra['total']}")
            elif extra.get("tribute"):
                if sum(o.param or 1 for o in cards) < extra["low"] or len(cards) > extra["high"]:
                    raise LineError(f"Tribute {extra['low']} to {extra['high']}")
            if not extra.get("tribute") and not extra.get("at_least") and not extra["low"] <= len(chosen) <= extra["high"]:
                raise LineError(f"choose {extra['low']} to {extra['high']} cards")
            self.plan.pop(0)
            self.pick(chosen)
            return True
        elif kind == "card" and verb == "cancel" and extra.get("cancel"):
            reply = struct.pack("<i", -1)
        elif kind == "unselect":
            if verb == "done" and (extra["finish"] or extra["cancel"]):
                reply = struct.pack("<i", -1)
            elif verb == "pick" or verb.isdigit():
                self.plan.pop(0)
                self.queue = [verb] if verb.isdigit() else items
                self.unselect(options, extra)
                return True
        elif kind == "place" and verb == "zone":
            self.place(options, extra["count"], items)
            self.plan.pop(0)
            return True
        elif kind == "position" and verb == "position":
            pos = {"attack": 1, "defense": 4, "facedown": 8}.get(arg)
            if pos not in options:
                raise LineError("position not possible")
            reply = struct.pack("<i", pos)
        elif kind == "sort" and verb == "order":
            wanted = [self.index(i, options) for i in arg.split()]
            if sorted(wanted) != list(range(len(options))):
                raise LineError("name every number once")
            reply = bytes(wanted.index(i) for i in range(len(options)))
        elif kind == "counter" and verb == "counters":
            taken = [int(i) for i in arg.split()]
            if len(taken) != len(options) or sum(taken) != extra["count"] or any(not 0 <= t <= o.param for t, o in zip(taken, options)):
                raise LineError(f"give one number per card, {extra['count']} in total")
            reply = struct.pack(f"<{len(taken)}H", *taken)
        elif kind == "hand" and verb in ("rock", "paper", "scissors"):
            reply = struct.pack("<i", {"scissors": 1, "rock": 2, "paper": 3}[verb])
        if reply is None:
            return False
        self.plan.pop(0)
        self.reply(reply)
        return True

    # prompts that a combo line reads differently

    def m15(self, r):  # MSG_SELECT_CARD
        kind, p, options, extra = super().m15(r)
        return kind, p, options, extra | dict(cancel=bool(r.data[1]))

    def m20(self, r):  # MSG_SELECT_TRIBUTE
        kind, p, options, extra = super().m20(r)
        return kind, p, options, extra | dict(cancel=bool(r.data[1]), tribute=True)

    def m23(self, r):  # MSG_SELECT_SUM
        p, at_least, total, low, high = r("BBIII")
        must = self._cards(r, r("I"), True)
        options = self._cards(r, r("I"), True)
        return "card", p, options, dict(low=low, high=high or len(options), total=total, at_least=bool(at_least), must=must)

    def m22(self, r):  # MSG_SELECT_COUNTER
        p, _, count, n = r("BHHI")
        options = []
        for _ in range(n):
            c, con, loc, seq, have = r("IBBBH")
            options.append(Option("counters", c, b"", con, loc, seq=seq, param=have))
        return "counter", p, options, dict(count=count)

    def m21(self, r):  # MSG_SORT_CHAIN
        p, n = r("BI")
        options = []
        for _ in range(n):
            c, con, loc, seq = r("IBII")
            options.append(Option("order", c, b"", con, loc, seq=seq))
        return "sort", p, options, {}

    m25 = m21  # MSG_SORT_CARD

    def m24(self, r):  # MSG_SELECT_DISFIELD
        kind, p, zones, extra = self.m18(r)
        return kind, p, zones, extra | dict(choose=True)

    def m132(self, r):  # MSG_ROCK_PAPER_SCISSORS
        return "hand", r("B"), [], {}

    def _bits(self, r, kind, fmt, first):
        p, count = r("BB")
        available = r(fmt)
        bits = [n for n in range(64) if available >> n & 1]
        names = [ignis.system_strings().get(first + n, str(1 << n)) for n in bits]
        return kind, p, [1 << n for n in bits], dict(count=count, texts=names)

    def m140(self, r):  # MSG_ANNOUNCE_RACE
        return self._bits(r, "race", "Q", 1020)

    def m141(self, r):  # MSG_ANNOUNCE_ATTRIB
        return self._bits(r, "attribute", "I", 1010)

    def m142(self, r):  # MSG_ANNOUNCE_CARD
        return "name", r("B"), [], {}

    def m143(self, r):  # MSG_ANNOUNCE_NUMBER
        _, p, options, _ = super().m143(r)
        return "number", p, options, dict(texts=[str(o) for o in options])

    # text

    def describe(self, o):
        where = "opp " if o.con != self.table.me else ""
        where += "material" if o.loc & E.OVERLAY else {E.MZONE: "field", E.SZONE: "spell/trap"}.get(o.loc, LOC_NAMES.get(o.loc, ""))
        if o.loc in (E.MZONE, E.SZONE):
            where += f" {o.seq + 1}"
        name = ignis.name(o.code) if o.code else "unknown card"
        text = f"{o.verb} {name} ({where})"
        if o.param and o.verb == "pick":
            text += f" value {o.param & 0xFFFF}" + (f" or {o.param >> 16}" if o.param >> 16 else "")
        return text + (f" : {o.text}" if o.text else "")

    def question(self):
        if not self.prompt:
            return "The duel is over." if self.over else "Waiting for the opponent."
        kind, options, extra = self.prompt
        head = {"idle": "Main Phase", "battle": "Battle Phase", "chain": "Chain?" + (" (mandatory)" if extra.get("forced") else " or 'pass'"),
                "yesno": f"yes or no: {ignis.name(extra['code']) + ' effect' if extra.get('code') else extra.get('text', '')}",
                "unselect": "pick, one by one" + (", or 'done'" if extra.get("finish") or extra.get("cancel") else ""),
                "card": f"pick {extra.get('low')} to {extra.get('high')}", "rematch": "rematch? yes or no",
                "place": f"zone, {extra.get('count')} to choose", "position": "position attack, defense or facedown",
                "counter": f"counters: remove {extra.get('count')}, one number per card", "hand": "rock, paper or scissors",
                "name": "announce a card name"}.get(kind, f"choose {extra.get('count', 1)}")
        if "total" in extra:
            head += f", values {'at least' if extra['at_least'] else 'exactly'} {extra['total']}"
            if extra["must"]:
                head += ", always included: " + ", ".join(map(self.describe, extra["must"]))
        if extra.get("cancel") and kind == "card":
            head += ", or 'cancel'"
        if kind in ("card", "unselect", "place") and self.hint:
            head += f" [{self.hint}]"
        if kind == "place":
            texts = [self.zone(z) for z in options]
        elif kind == "position":
            texts = [POSITIONS[p] for p in options]
        else:
            texts = extra.get("texts") or [self.describe(o) if isinstance(o, Option) else o for o in options]
            if kind == "unselect":
                texts[extra["selectable"]:] = [f"{t} (already chosen)" for t in texts[extra["selectable"]:]]
        rows = [f"  {n}. {t}" for n, t in enumerate(texts, 1)]
        rows += [f"  {k}" for k in ("battle", "main2", "end") if extra.get(k) is not None]
        clock = f" ({self.seconds} seconds left)" if self.seconds else ""
        return f"MY DECISION{clock}: {head}\n" + "\n".join(rows)


# background process


class Link:
    """The connection to EDOPro."""

    def __init__(self, sock):
        self.sock, self.buffer = sock, b""

    def send(self, kind, data=b""):
        self.sock.sendall(struct.pack("<HB", len(data) + 1, kind) + data)

    def read(self):
        """Complete packets, or None when the other side is gone."""
        try:
            data = self.sock.recv(1 << 16)
        except ConnectionError:
            data = b""
        if not data:
            return None
        self.buffer += data
        out = []
        while len(self.buffer) >= 2 and len(self.buffer) >= 2 + (size := int.from_bytes(self.buffer[:2], "little")):
            out.append((self.buffer[2], self.buffer[3 : 2 + size]))
            self.buffer = self.buffer[2 + size :]
        return out


def serve(o):
    folder = DUELS / time.strftime("%Y-%m-%d %H-%M-%S")
    folder.mkdir(parents=True)
    CONTROL.unlink(missing_ok=True)
    control = socket.socket(socket.AF_UNIX)
    control.bind(str(CONTROL))
    control.listen()
    link, seat = None, Seat(Deck(o["deck"]), lambda *a: link.send(*a), o["name"], not o["second"])
    ignis.cards()
    waiting = None  # (connection, deadline)
    told = written = 0
    seat.say(f"waiting for the room at {o['host']}:{o['port']}")

    def answer(conn, extra=""):
        nonlocal told
        new, told = seat.table.log[told:], len(seat.table.log)
        board = "\n" + seat.table.show() + "\n" if seat.table.turn else ""
        try:
            conn.sendall("\n".join(new + [extra] * bool(extra) + [board, seat.question()]).encode())
        except OSError:
            pass  # the command was stopped, the duel goes on
        conn.close()

    try:
        while True:
            if link is None and not seat.over:
                try:
                    link = Link(socket.create_connection((o["host"], o["port"]), timeout=2))
                    link.sock.settimeout(None)
                    time.sleep(2)  # the port is open a moment before the room exists, and the first to join would be its host
                    seat.join(o["password"])
                except OSError:
                    link = None
            ready, _, _ = select.select([control] + ([link.sock] if link else []), [], [], 1)
            if link and link.sock in ready:
                packets = link.read()
                if packets is None and not seat.table.turn:
                    seat.say("the room was closed before the duel, waiting for the next one")
                    link.sock.close()
                    link = None
                elif packets is None:
                    seat.say("the connection is closed")
                    seat.over = True
                for p in packets or ():
                    seat.packet(*p)
            if control in ready:
                conn, _ = control.accept()
                line = conn.makefile().readline()
                if not line:  # only a check whether a duel is running
                    conn.close()
                    continue
                ask = json.loads(line)
                if waiting:
                    answer(waiting[0], "(another command took over)")
                waiting = conn, time.time() + ask["timeout"]
                if ask["do"] == "steps":
                    if ask["why"]:
                        seat.say(f"# {ask['why']}")
                    if seat.prompt:
                        seat.say("> " + " | ".join(ask["steps"]))
                        seat.do(ask["steps"])
                    else:
                        seat.say("nothing to decide right now, steps ignored")
                elif ask["do"] == "say" and link:
                    link.send(CHAT, ask["text"][:255].encode("utf-16-le") + b"\0\0")
                    waiting = answer(conn)
                elif ask["do"] == "show":
                    waiting = answer(conn)
                elif ask["do"] == "quit":
                    if link and seat.table.turn and not seat.over:
                        link.send(SURRENDER)
                    seat.over = True
            if seat.replay:
                (folder / "duel.yrpX").write_bytes(seat.replay)
                seat.say(f"replay: {folder / 'duel.yrpX'}")
                seat.replay = None
            if waiting and (seat.prompt or seat.over or time.time() > waiting[1]):
                waiting = answer(waiting[0])
            if len(seat.table.log) > written:
                with open(folder / "log.txt", "a") as f:
                    f.write("\n".join(seat.table.log[written:]) + "\n")
                written = len(seat.table.log)
            if seat.over and told == len(seat.table.log):
                return
            if seat.over and link:
                link.sock.close()
                link = None
    finally:
        CONTROL.unlink(missing_ok=True)


# commands


def request(**ask):
    with socket.socket(socket.AF_UNIX) as s:
        try:
            s.connect(str(CONTROL))
        except OSError:
            raise SystemExit("No duel is running. Start with: ./lab duel join")
        s.sendall(json.dumps(ask).encode() + b"\n")
        return s.makefile().read()


# Worth a look before passing again. Setting a card, drawing and phases without a fight are not.
EVENTS = (": CL", "Summon", "attacks", "-- Battle Phase", "-- End Phase", "== ", "STOPPED", "ERROR", " writes: ", "MY DECISION: ")


def watch(timeout):
    """Passes until something happens that could change the decision. Returns everything since the first pass."""
    out, end = [], time.time() + timeout
    while True:
        text = request(do="steps", steps=["pass"], why="", timeout=max(1, end - time.time()))
        events, _, question = text.partition("MY DECISION")
        log = events.split("\n\nTurn ")[0]
        out.append(log)
        routine = "Chain? or 'pass'" in question.split("\n")[0] and not any(e in log for e in EVENTS)
        if not routine or time.time() > end:
            return "\n".join(out[:-1] + [text])


def running():
    with socket.socket(socket.AF_UNIX) as s:
        return s.connect_ex(str(CONTROL)) == 0


def join(host, port, password, deck, name, second, timeout):
    if running():
        raise SystemExit("A duel is already running, end it with: ./lab duel quit")
    problems = Deck(deck).problems()
    if problems:
        raise SystemExit("\n".join(problems))
    DUELS.mkdir(parents=True, exist_ok=True)
    CONTROL.unlink(missing_ok=True)
    options = dict(host=host, port=port, password=password, deck=str(Path(deck).resolve()), name=name, second=second)
    with open(DUELS / "errors.log", "w") as err:
        subprocess.Popen([sys.executable, "-m", "ygolab.live", json.dumps(options)], cwd=ROOT, stdin=subprocess.DEVNULL,
                         stdout=err, stderr=err, start_new_session=True)
    for _ in range(100):
        if running():
            return request(do="wait", timeout=timeout)
        time.sleep(0.1)
    raise SystemExit("The duel client did not start:\n" + (DUELS / "errors.log").read_text())


if __name__ == "__main__":
    serve(json.loads(sys.argv[1]))
