import tempfile
import unittest
from math import comb
from pathlib import Path

from ygolab import carddb, odds, update
from ygolab.deck import Deck
from ygolab.paths import CARDS, DECKS

MAGNET = DECKS / "amazoness-magnet"
HAND = "hand: Forbidden Spell; Infinite Imperm; Ash Blossom; Fuwalos; Droll\n"


def deck(text):
    f = Path(tempfile.mkdtemp()) / "deck.txt"
    f.write_text(text)
    return Deck(f)


class Odds(unittest.TestCase):
    def test_overlapping_groups_count_each_card_once(self):
        d = deck("[main]\n3 A\n2 B\n35 C\n[group:x]\nA\nB\n[group:y]\nB\n")
        self.assertAlmostEqual(odds.probability(d, "x>=1"), 1 - comb(35, 5) / comb(40, 5))
        self.assertAlmostEqual(odds.probability(d, "y==2 and x==2"), comb(35, 3) / comb(40, 5))

    def test_all_hands_add_up_to_one(self):
        d = deck("[main]\n3 A\n2 B\n35 C\n[group:x]\nA\n[group:y]\nB\n")
        self.assertAlmostEqual(odds.probability(d, "x>=0"), 1)

    def test_group_with_unknown_card_is_an_error(self):
        with self.assertRaises(ValueError):
            deck("[main]\n3 A\n[group:x]\nTypo\n")


class Numbers(unittest.TestCase):
    def test_ranges(self):
        t = carddb.number_test
        self.assertEqual([t("4", 4), t("<=4", 5), t(">=4", 5), t("3-5", 5), t("4", None)], [True, False, True, True, False])


class Changes(unittest.TestCase):
    def test_compare_finds_each_kind_of_change(self):
        card = lambda i, desc="x", ban=None, date=None: {
            "id": i, "name": str(i), "desc": desc, "banlist_info": {"ban_tcg": ban}, "misc_info": [{"tcg_date": date}]}
        old = {i: card(i) for i in (1, 2, 3)}
        new = {1: card(1, "y"), 2: card(2, ban="Limited"), 3: card(3, date="2027-01-28"), 4: card(4)}
        got = {k: [c["id"] for c in v] for k, v in update.compare(old, new).items()}
        self.assertEqual(got, {"New cards": [4], "Now released in the TCG": [3], "TCG list changes": [2], "Changed texts": [1]})


@unittest.skipUnless(CARDS.exists(), "run ./lab setup first")
class Engine(unittest.TestCase):
    def run_line(self, steps, head=HAND, **k):
        from ygolab.line import Line, Run

        f = Path(tempfile.mkdtemp()) / "t.line"
        f.write_text(f"deck: {MAGNET / 'deck.txt'}\n{head}\nsteps:\n{steps}")
        return Run(Line(f), **k).play()

    def assertStops(self, text, steps, **k):
        from ygolab.line import LineError

        with self.assertRaises(LineError) as e:
            self.run_line(steps, **k)
        self.assertIn(text, str(e.exception))

    def test_every_saved_line(self):
        total, failed = update.play_lines()
        self.assertGreater(total, 0)
        self.assertEqual(failed, [])

    def test_illegal_step_shows_the_legal_ones(self):
        self.assertStops("summon Amazoness Spellcaster", "summon War Chief\n")

    def test_failed_checks_stop_the_line(self):
        self.assertStops("Swordmaster is not there", "summon Forbidden Spell\nexpect field: Swordmaster\n")
        self.assertStops("field also has", "summon Forbidden Spell\nexpect field:\n")
        self.assertStops("1 summons", "summon Forbidden Spell\nexpect summons 2\n")
        self.assertStops("this is legal", "cannot summon Forbidden Spell\n")

    def test_only_one_normal_summon(self):
        self.assertStops("not legal here", "summon Forbidden Spell\nsummon Ash Blossom\n")

    def test_short_name_that_fits_two_cards(self):
        self.assertStops("fits several cards", "summon Amazoness\n")

    def test_replay_ends_on_the_same_board(self):
        from ygolab import replay
        from ygolab.line import Line, Run

        run = Run(Line(MAGNET / "lines" / "spellcaster-their-turn.line")).play()
        self.assertEqual(replay.rerun(replay.build(run.decks, run.responses)), run.board)

    def test_ash_blossom_stops_the_first_search(self):
        from ygolab.line import Line, interruptions

        hit, stopped, board, _ = next(interruptions(Line(MAGNET / "lines" / "spellcaster.line"), "Ash Blossom & Joyous Spring"))
        self.assertIn("Forbidden Spell Dance", hit)
        self.assertEqual(stopped, "pick War Chief")
        self.assertNotIn("Amazoness War Chief", board["hand"])


if __name__ == "__main__":
    unittest.main()
