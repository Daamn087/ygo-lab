import random
import struct
import unittest

from ygolab import engine as E
from ygolab.live import Option, Seat, sums
from ygolab.paths import CARDS, DECKS

MAGNET = DECKS / "amazoness-magnet"


def random_step(seat, rng):
    """Any legal looking step. Selections that do not add up are refused by the Seat, not by the engine."""
    kind, options, extra = seat.prompt
    n = len(options)
    if kind in ("idle", "battle"):
        ways = [str(i + 1) for i in range(n)] * 3 + [k for k in ("battle", "main2", "end") if extra.get(k) is not None]
        return rng.choice(ways)
    if kind == "chain":
        return str(rng.randint(1, n)) if extra["forced"] or rng.random() < 0.6 else "pass"
    if kind in ("yesno", "rematch"):
        return rng.choice(["yes", "yes", "no"])
    if kind == "card":
        if extra.get("cancel") and rng.random() < 0.1:
            return "cancel"
        k = rng.randint(max(extra["low"], 1), max(1, min(extra["high"], n))) if "total" not in extra else rng.randint(1, n)
        return "pick " + "; ".join(str(i + 1) for i in rng.sample(range(n), k))
    if kind == "unselect":
        if extra["finish"] and rng.random() < 0.5:
            return "done"
        return str(rng.randint(1, extra["selectable"])) if extra["selectable"] else "done"
    if kind == "place":
        return "zone " + seat.zone(rng.choice(options))
    if kind == "position":
        return "position " + {1: "attack", 4: "defense", 8: "facedown"}[rng.choice(options)]
    if kind == "option":
        return str(rng.randint(1, n))
    if kind in ("number", "race", "attribute"):
        return "announce " + "; ".join(rng.sample(extra["texts"], extra.get("count", 1)))
    raise AssertionError(kind)


@unittest.skipUnless(CARDS.exists(), "run ./lab setup first")
class Live(unittest.TestCase):
    def table(self, **k):
        from tests.host import Table
        from ygolab.deck import Deck

        return Table([Deck(MAGNET / "deck.txt")] * 2, **k)

    def assertSameBoard(self, table):
        for p in (0, 1):
            for seat in table.seats:
                for loc in (E.MZONE, E.SZONE, E.HAND, E.GRAVE, E.REMOVED, E.EXTRA, E.DECK):
                    real = table.duel.query(p, loc)
                    mine = seat.table.zones[p][loc]
                    self.assertEqual(len([c for c in mine if c]), len([c for c in real if c]), (p, loc))
                    if loc == E.DECK or loc == E.EXTRA:
                        continue
                    for a, b in zip(mine, real):
                        if a and a.code:
                            self.assertEqual(a.code, b[0], (p, loc))
                        if p == seat.table.me or loc == E.GRAVE:
                            self.assertEqual(bool(a), bool(b))
                            if a:
                                self.assertTrue(a.code)

    def test_random_duels(self):
        """No answer is rejected by the engine, and both players track the board correctly."""
        for n in range(25):
            with self.subTest(seed=n):
                rng = random.Random(n)
                tries = 0

                def decide(seat):
                    nonlocal tries
                    tries += 1
                    self.assertLess(tries, 20000, seat.question())
                    seat.question(), seat.table.show()
                    seat.do([random_step(seat, rng)])

                t = self.table(seed=(n + 1, 2, 3, 4)).play(decide, turns=12)
                self.assertFalse(t.rejected, t.seats[0].table.log[-15:])
                self.assertEqual(t.duel.errors, [])
                if t.seats[0].table.turn > 12:  # stopped at the start of a turn, nothing half done
                    self.assertSameBoard(t)
                t.duel.close()

    def line_duel(self, name, opponent=None):
        """A saved combo line played as one plan, going first against a hand of vanilla monsters or hand traps."""
        from tests.host import Table
        from ygolab.line import CHECKS, Line, Run

        line = Line(MAGNET / "lines" / f"{name}.line")
        if opponent:
            line.meta["opp_hand"] = opponent
        steps = [s.raw for s in line.steps if s.verb not in CHECKS + ("note",)]
        t = Table([line.deck] * 2, shuffle=False, orders=Run(line).decks)
        asked = []

        def decide(seat):
            if seat is t.seats[0] and not asked:
                asked.append(seat.question())
                return seat.do(steps)
            if seat is t.seats[1] and "Ash Blossom" in seat.question() and opponent:
                return seat.do(["activate Ash Blossom"])
            asked.append(seat.question())
            raise StopIteration

        with self.assertRaises(StopIteration):
            t.play(decide)
        return t, asked

    def test_whole_combo_as_one_plan(self):
        t, _ = self.line_duel("spellcaster")
        self.assertEqual(t.seats[0].plan, [])
        self.assertNotIn("STOPPED", "\n".join(t.seats[0].table.log))
        board = t.seats[0].table.show()
        for card in ("Amazoness Swordmaster", "I:P Masquerena", "Amazoness Dramatic Rescue (Set)"):
            self.assertIn(card, board)
        self.assertNotIn("Dramatic Rescue (Set)", t.seats[1].table.show())

    def test_plan_stops_when_the_opponent_answers(self):
        t, asked = self.line_duel("spellcaster", "Ash Blossom & Joyous Spring")
        log = "\n".join(t.seats[0].table.log)
        self.assertIn("STOPPED: the opponent did something", log)
        self.assertIn("opp: CL2 Ash Blossom & Joyous Spring", log)
        self.assertEqual(t.seats[0].plan, [])

    def test_playing_second_flips_the_sides(self):
        t, _ = self.line_duel("spellcaster")
        opponent = t.seats[1].table
        self.assertEqual(opponent.me, 1)
        self.assertIn("opp: Normal Summon Amazoness Spellcaster", "\n".join(opponent.log))


class Answers(unittest.TestCase):
    def test_wrong_step_is_not_sent(self):
        sent = []
        seat = Seat(None, lambda kind, data=b"": sent.append(data))
        seat.ask("card", [Option("pick", 0, b"", 0, E.HAND, seq=n) for n in range(3)], dict(low=2, high=2))
        for bad in ("pick 1", "pick 1; 1", "pick 4; 1", "yes", "end"):
            seat.do([bad])
            self.assertEqual(sent, [], bad)
        seat.do(["pick 3; 1"])
        self.assertEqual(sent, [struct.pack("<iI2I", 0, 2, 2, 0)])

    def test_level_sums(self):
        cards = lambda *levels: [Option("pick", 0, b"", param=v) for v in levels]
        self.assertTrue(sums(cards(4, 4), 8, False))
        self.assertFalse(sums(cards(4, 3), 8, False))
        self.assertTrue(sums(cards(4 | 1 << 16, 7), 8, False))
        self.assertTrue(sums(cards(5, 4), 8, True))
        self.assertFalse(sums(cards(8, 4), 8, True))


if __name__ == "__main__":
    unittest.main()
