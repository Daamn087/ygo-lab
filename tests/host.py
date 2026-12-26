"""A small stand-in for an EDOPro room: real engine, two Seats, and each one only gets what EDOPro would send it."""
import random
import struct

from ygolab import engine as E
from ygolab.deck import code
from ygolab.live import PROMPTS, RESPONSE, Seat
from ygolab.table import read_query

PUBLIC = ~(0x1 | 0x4 | 0x8 | 0x10 | 0x20 | 0x40 | 0x80 | 0x100 | 0x200 | 0x400 | 0x800 | 0x80000 | 0x200000 | 0x400000 | 0x800000)
QUERY = 0x3981FFF


def blank(data, *offsets):
    data = bytearray(data)
    for o in offsets:
        data[o : o + 4] = bytes(4)
    return bytes(data)


def views(msg, d):
    """(owner, what the owner sees, what the other player sees). owner None: both see the same."""
    if msg == 50:
        loc, pos = d[15], struct.unpack_from("<I", d, 20)[0]
        hidden = not loc & (E.GRAVE | E.OVERLAY) and (loc & (E.DECK | E.HAND) or pos & E.FACEDOWN)
        return d[14], d, blank(d, 0) if hidden else d
    if msg == 90:
        n = struct.unpack_from("<I", d, 1)[0]
        return d[0], d, blank(d, *(5 + 8 * i for i in range(n) if not d[9 + 8 * i] & 5))
    if msg in (33, 39):
        n = struct.unpack_from("<I", d, 1)[0]
        return d[0], d, blank(d, *(5 + 4 * i for i in range(n)))
    if msg == 54:
        return None, blank(d, 0), None
    return None, d, None


def prompt_view(msg, d):
    """EDOPro removes the names of the opponent's cards from selections."""
    size = 14 if msg in (15, 26) else 11 if msg == 20 else 0
    if not size:
        return d
    out, pos = bytearray(d), 10 if msg != 26 else 11
    for _ in range(2 if msg == 26 else 1):
        n = struct.unpack_from("<I", d, pos)[0]
        pos += 4
        for _ in range(n):
            if d[pos + 4] != d[0]:
                out[pos : pos + 4] = bytes(4)
            pos += size
    return bytes(out)


class Table:
    """on_prompt(seat) is called whenever a Seat has to decide."""

    def __init__(self, decks, seed=(1, 2, 3, 4), shuffle=True, orders=None, flags=E.FLAGS & ~E.PSEUDO_SHUFFLE):
        self.answers = []
        self.seats = [Seat(d, self.sender(p), f"P{p}") for p, d in enumerate(decks)]
        if orders is None:
            orders = [tuple([code(n) for n in part.elements()] for part in (d.main, d.extra)) for d in decks]
            if shuffle:  # the room shuffles, the engine does not
                for main, _ in orders:
                    random.Random(repr(seed)).shuffle(main)
        self.duel = E.Duel(orders, seed, flags=flags if shuffle else E.FLAGS)
        self.rejected, self.won = False, None
        for p, s in enumerate(self.seats):
            sizes = [len(x) for o in orders for x in o]
            s.message(4, struct.pack("<BIIHHHH", p, 8000, 8000, *sizes))

    def sender(self, p):
        return lambda kind, data=b"": self.answers.append((p, data)) if kind == RESPONSE else None

    def refresh(self):
        for p in (0, 1):
            for loc in (E.MZONE, E.SZONE, E.HAND):
                n = E.C.c_uint32()
                info = E.QueryInfo(QUERY, p, loc, 0, 0)
                raw = E.C.string_at(self.duel.lib.OCG_DuelQueryLocation(self.duel.ptr, E.C.byref(n), E.C.byref(info)), n.value)
                self.seats[p].message(6, bytes([p, loc]) + raw)
                public, pos = b"", 4
                while pos < len(raw):
                    q, pos = read_query(raw, pos)
                    if q is None:
                        public += b"\0\0"
                        continue
                    known = q.get(0x100000, b"\0")[0] or q[0x2][0] & 5
                    for flag, body in q.items():
                        if known or flag & PUBLIC:
                            public += struct.pack("<HI", len(body) + 4, flag) + body
                self.seats[1 - p].message(6, bytes([p, loc]) + struct.pack("<I", len(public)) + public)

    def play(self, on_prompt, turns=20):
        while True:
            status = self.duel.process()
            for msg, d in self.duel.messages():
                if msg == 1:
                    self.rejected = True
                    return self
                if msg in PROMPTS:
                    self.refresh()
                    asked = self.seats[d[0]]
                    asked.message(msg, prompt_view(msg, d))
                    while not self.answers:
                        on_prompt(asked)
                    continue
                if msg == 2 and d[0] in (1, 2, 3, 5):
                    self.seats[d[1]].message(msg, d)
                    continue
                owner, full, other = views(msg, d)
                for p, s in enumerate(self.seats):
                    s.message(msg, full if owner is None or p == owner else other)
                if msg == 5:  # the room ends the duel, the engine alone would go on
                    self.won = d[0]
                    return self
            if status == E.END or self.seats[0].table.turn > turns or self.duel.errors:
                return self
            if status == E.AWAITING:
                (_, data), self.answers = self.answers[0], []
                self.duel.respond(data)
