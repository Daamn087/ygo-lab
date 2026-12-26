"""What one player can see of a running duel, built from the messages EDOPro sends to that player."""
from . import engine as E
from . import ignis
from .line import LOC_NAMES, Reader

PHASES = {1: "Draw Phase", 2: "Standby Phase", 4: "Main Phase 1", 8: "Battle Phase", 0x100: "Main Phase 2", 0x200: "End Phase"}
POSITIONS = {1: "ATK", 2: "Set ATK", 4: "DEF", 8: "Set DEF"}
FIXED = {E.MZONE: 7, E.SZONE: 8}  # zones keep their number, everything else is a pile
STATUS_NEGATED = 1


class Card:
    def __init__(self, code=0, pos=0):
        self.code, self.pos = code, pos
        self.atk = self.defense = None
        self.materials, self.counters, self.status = [], [], 0

    @property
    def facedown(self):
        return bool(self.pos & E.FACEDOWN)

    def __str__(self):
        text = ignis.name(self.code) if self.code else "unknown card"
        monster = ignis.cards().get(self.code, {}).get("type", 0) & 1
        if self.facedown:
            text += " (Set)"
        elif monster and self.atk is not None:
            text += f" {self.atk}" if ignis.cards()[self.code]["type"] & ignis.TYPE_LINK else f" {self.atk}/{self.defense}"
            text += f" {POSITIONS.get(self.pos, '')}"
        if self.status & STATUS_NEGATED and not self.facedown:
            text += " NEGATED"
        if self.materials:
            text += f" [materials: {', '.join(map(ignis.name, self.materials))}]"
        for c in self.counters:
            text += f" [{c >> 16} counters]"
        return text


def read_query(data, pos):
    """One card of an update: ({flag: bytes} or None for an empty zone, next position)."""
    out = {}
    while True:
        size = int.from_bytes(data[pos : pos + 2], "little")
        if not size:
            return None, pos + 2
        flag = int.from_bytes(data[pos + 2 : pos + 6], "little")
        out[flag] = data[pos + 6 : pos + 2 + size]
        pos += 2 + size
        if flag == 0x80000000:
            return out, pos


class Table:
    def __init__(self):
        self.me = 0
        self.log = []
        self.seen = set()  # opponent's cards whose text is already in the log
        self.start(8000, 8000, (0, 0), (0, 0))

    def start(self, lp0, lp1, decks, extras):
        self.lp = [lp0, lp1]
        self.zones = [{E.DECK: [Card() for _ in range(decks[p])], E.EXTRA: [Card() for _ in range(extras[p])], E.HAND: [],
                       E.GRAVE: [], E.REMOVED: [], E.MZONE: [None] * 7, E.SZONE: [None] * 8} for p in (0, 1)]
        self.turn, self.turn_player, self.phase = 0, 0, 0
        self.summons = [0, 0]
        self.chain = []  # (player, passcode)

    def say(self, text):
        self.log.append(text)

    def who(self, p):
        return "me" if p == self.me else "opp"

    def label(self, code):
        return ignis.name(code) if code else "a card"

    def reveal(self, p, code):
        """The text of every card the opponent uses for the first time."""
        if p == self.me or not code or code in self.seen:
            return
        self.seen.add(code)
        c = ignis.cards().get(code)
        if c:
            self.say("      | " + c["desc"].replace("\r", "").replace("\n", "\n      | "))

    def at(self, con, loc, seq):
        zone = self.zones[con].get(loc & 0x7F, [])
        return zone[seq] if seq < len(zone) else None

    # board

    def show(self):
        out = [f"Turn {self.turn} ({self.who(self.turn_player)}), {PHASES.get(self.phase, 'Battle Phase' if self.phase else '-')}, "
               f"Summons this turn: me {self.summons[self.me]}, opp {self.summons[1 - self.me]}"]
        for p in (1 - self.me, self.me):
            z = self.zones[p]
            out.append(f"{self.who(p).upper()}  {self.lp[p]} LP, hand {len(z[E.HAND])}, Deck {len(z[E.DECK])}, Extra Deck {len(z[E.EXTRA])}")
            rows = [("monsters", [f"[{'emz' if n == 5 else 'emz2' if n == 6 else n + 1}] {c}" for n, c in enumerate(z[E.MZONE]) if c]),
                    ("spells/traps", [f"[{'field' if n == 5 else n + 1}] {c}" for n, c in enumerate(z[E.SZONE]) if c]),
                    ("hand", [str(c) if p != self.me else ignis.name(c.code) for c in z[E.HAND] if c.code]),
                    ("GY", [ignis.name(c.code) for c in z[E.GRAVE]]),
                    ("banished", [str(c) if c.facedown else ignis.name(c.code) for c in z[E.REMOVED]])]
            out += [f"  {name}: {'; '.join(cards)}" for name, cards in rows if cards]
        if self.chain:
            out.append("Chain: " + " <- ".join(f"CL{n} {self.who(p)} {ignis.name(c)}" for n, (p, c) in enumerate(self.chain, 1)))
        return "\n".join(out)

    # messages

    def handle(self, msg, data):
        f = getattr(self, f"m{msg}", None)
        if f:
            f(Reader(data))

    def _update(self, card, q):
        num = lambda flag, signed=False: int.from_bytes(q[flag], "little", signed=signed) if flag in q else None
        card.code = num(0x1) or card.code
        for name, flag in (("pos", 0x2), ("status", 0x80000)):
            if (v := num(flag)) is not None:
                setattr(card, name, v)
        card.atk, card.defense = num(0x100, True), num(0x200, True)
        for name, flag in (("materials", 0x10000), ("counters", 0x20000)):
            if flag in q:
                body = q[flag][4:]
                setattr(card, name, [int.from_bytes(body[i : i + 4], "little") for i in range(0, len(body), 4)])
        return card

    def m4(self, r):  # MSG_START
        self.me = r("B") & 0xF
        lp0, lp1, d0, e0, d1, e1 = r("IIHHHH")
        self.start(lp0, lp1, (d0, d1), (e0, e1))
        self.say(f"== Duel starts, I go {'second' if self.me else 'first'}")

    def m5(self, r):  # MSG_WIN
        p, _ = r("BB")
        self.say("== Draw" if p > 1 else f"== {'I win' if p == self.me else 'I lose'}")

    def m6(self, r):  # MSG_UPDATE_DATA
        p, loc, size = r("BBI")
        pos, end = r.pos, r.pos + size
        cards = []
        while pos < end:
            q, pos = read_query(r.data, pos)
            cards.append(q)
        old = self.zones[p][loc]
        new = []
        for n, q in enumerate(cards):
            new.append(None if q is None else self._update(old[n] if n < len(old) and old[n] else Card(), q))
        if loc in FIXED:
            new = (new + [None] * FIXED[loc])[: FIXED[loc]]
        self.zones[p][loc] = new

    def m7(self, r):  # MSG_UPDATE_CARD
        p, loc, seq = r("BBB")
        card = self.at(p, loc, seq)
        q, _ = read_query(r.data, r.pos)
        if card and q:
            self._update(card, q)

    def m31(self, r):  # MSG_CONFIRM_CARDS
        p, n = r("BI")
        for _ in range(n):
            code, con, loc, seq = r("IBBI")
            if con != self.me:
                self.say(f"   opp shows {self.label(code)} in the {LOC_NAMES.get(loc, '?')}")
                self.reveal(con, code)
                if (card := self.at(con, loc, seq)) and code:
                    card.code = code

    def m30(self, r):  # MSG_CONFIRM_DECKTOP
        p, n = r("BI")
        self.say(f"   top of {self.who(p)} Deck: " + ", ".join(self.label(r("IBBI")[0]) for _ in range(n)))

    def m33(self, r):  # MSG_SHUFFLE_HAND
        p, n = r("BI")
        self.zones[p][E.HAND] = [Card(r("I")) for _ in range(n)]

    def m35(self, r):  # MSG_SWAP_GRAVE_DECK
        z = self.zones[r("B")]
        z[E.GRAVE], z[E.DECK] = z[E.DECK], z[E.GRAVE]
        self.say("   Deck and GY are swapped")

    def m36(self, r):  # MSG_SHUFFLE_SET_CARD
        loc, n = r("BB")
        for _ in range(n):
            con, l, seq, _ = r("BBII")
            if card := self.at(con, l, seq):
                card.code = 0

    def m40(self, r):  # MSG_NEW_TURN
        self.turn += 1
        self.summons = [0, 0]
        self.turn_player = r("B") & 1
        self.say(f"== Turn {self.turn}, {self.who(self.turn_player)}")

    def m41(self, r):  # MSG_NEW_PHASE
        self.phase = r("H")
        if self.phase in PHASES:
            self.say(f"-- {PHASES[self.phase]}")

    def m50(self, r):  # MSG_MOVE
        code = r("I")
        (pc, pl, ps, pp), (nc, nl, ns, np) = r("BBII"), r("BBII")
        card = Card(code)
        if pl & E.OVERLAY:
            host = self.at(pc, pl, ps)
            if host and code in host.materials:
                host.materials.remove(code)
        elif pl:
            zone = self.zones[pc][pl]
            if ps < len(zone) and zone[ps]:
                card = zone[ps]
                if pl in FIXED:
                    zone[ps] = None
                else:
                    zone.pop(ps)
        code = code or (card.code if nl not in (E.DECK, E.EXTRA) else 0)
        moved = pl & 0x7F != nl & 0x7F or pc != nc or pl & E.OVERLAY or nl & E.OVERLAY
        if nl & E.OVERLAY:
            if host := self.at(nc, nl, ns):
                host.materials.append(code)
        elif nl:
            if moved:
                card = Card()
            card.code, card.pos = code, np
            zone = self.zones[nc][nl]
            if nl in FIXED:
                zone[ns] = card
            else:
                zone.insert(ns, card)
        if moved:
            place = lambda l: "material" if l & E.OVERLAY else {E.MZONE: "monster zone", E.SZONE: "spell/trap zone"}.get(l, LOC_NAMES.get(l, "nowhere"))
            owner = self.who(pc) + (f" to {self.who(nc)}" if pc != nc else "")
            self.say(f"   {owner}: {self.label(code)} {place(pl)} -> {place(nl)}{' (Set)' if nl in FIXED and np & E.FACEDOWN else ''}")

    def m53(self, r):  # MSG_POS_CHANGE
        code, con, loc, seq, _, pos = r("IBBBBB")
        if card := self.at(con, loc, seq):
            card.pos, card.code = pos, code or card.code
        self.say(f"   {self.who(con)}: {self.label(code)} is now {POSITIONS.get(pos, 'face-up')}")

    def m55(self, r):  # MSG_SWAP
        a, b = r("IBBII")[1:4], r("IBBII")[1:4]
        za, zb = self.zones[a[0]][a[1]], self.zones[b[0]][b[1]]
        za[a[2]], zb[b[2]] = zb[b[2]], za[a[2]]
        self.say("   two cards switch places")

    def _summon(self, r, kind):
        code, con = r("IB")
        self.summons[con] += 1
        self.say(f"{self.who(con)}: {kind} {self.label(code)} (Summon {self.summons[con]} this turn)")
        self.reveal(con, code)

    def m60(self, r):  # MSG_SUMMONING
        self._summon(r, "Normal Summon")

    def m62(self, r):  # MSG_SPSUMMONING
        self._summon(r, "Special Summon")

    def m64(self, r):  # MSG_FLIPSUMMONING
        self._summon(r, "Flip Summon")

    def m70(self, r):  # MSG_CHAINING
        code = r("I")
        r("BBII")
        con, _, _, desc, n = r("BBIQI")
        self.chain = self.chain[: n - 1] + [(con, code)]
        text = ignis.describe(desc) if desc >> 20 else ""
        self.say(f"{self.who(con)}: CL{n} {self.label(code)}{': ' + text if text else ''}")
        self.reveal(con, code)

    def m74(self, r):  # MSG_CHAIN_END
        self.chain = []

    def m75(self, r):  # MSG_CHAIN_NEGATED
        self.say(f"   CL{r('B')} activation negated")

    def m76(self, r):  # MSG_CHAIN_DISABLED
        self.say(f"   CL{r('B')} effect negated")

    def m83(self, r):  # MSG_BECOME_TARGET
        cards = [self.at(*r("BBII")[:3]) for _ in range(r("I"))]
        self.say("   targets " + ", ".join(self.label(c.code) for c in cards if c))

    def m90(self, r):  # MSG_DRAW
        p, n = r("BI")
        codes = [r("II")[0] for _ in range(n)]
        del self.zones[p][E.DECK][max(0, len(self.zones[p][E.DECK]) - n):]
        self.zones[p][E.HAND] += [Card(c) for c in codes]
        self.say(f"   {self.who(p)}: draw {n}" + (": " + ", ".join(map(self.label, codes)) if any(codes) else ""))

    def _lp(self, r, sign, text):
        p, n = r("BI")
        self.lp[p] = max(0, self.lp[p] + sign * n)
        self.say(f"   {self.who(p)}: {text} {n}, now {self.lp[p]} LP")

    def m91(self, r):  # MSG_DAMAGE
        self._lp(r, -1, "takes")

    def m92(self, r):  # MSG_RECOVER
        self._lp(r, 1, "gains")

    def m100(self, r):  # MSG_PAY_LPCOST
        self._lp(r, -1, "pays")

    def m94(self, r):  # MSG_LPUPDATE
        p, n = r("BI")
        self.lp[p] = n
        self.say(f"   {self.who(p)}: now {n} LP")

    def m110(self, r):  # MSG_ATTACK
        a, b = r("BBII"), r("BBII")
        target = self.at(*b[:3]) if b[1] else None
        self.say(f"{self.who(a[0])}: {self.at(*a[:3])} attacks {target or 'directly'}")

    def m120(self, r):  # MSG_MISSED_EFFECT
        r("BBII")
        self.say(f"   ! {self.label(r('I'))} missed the timing")
