import random
import tempfile
import unittest
from collections import Counter
from pathlib import Path

from ygolab import engine as E
from ygolab import score
from ygolab.deck import Deck, code
from ygolab.line import LineError
from ygolab.paths import CARDS, DECKS

MAGNET = DECKS / "amazoness-magnet" / "deck.txt"
LINE = f"""
title: Ash on Reinforcement
deck: {MAGNET}
hand: War Chief; Ash Blossom; Fuwalos; Droll; Magnet Bonding
opp_hand: Reinforcement of the Army; Dark Hole; Dark Hole; Dark Hole; Dark Hole
opp_deck: Amazoness War Chief; Amazoness Fighter - Instant Kill Dance
opp_known: Reinforcement of the Army
opp_list: {MAGNET}

steps:
scene
end
opp: activate Reinforcement of the Army
SPOT
"""


@unittest.skipUnless(CARDS.exists(), "run ./lab setup first")
class Score(unittest.TestCase):
    def line(self, text=LINE.replace("SPOT", "spot")):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = Path(folder.name) / "spot.line"
        path.write_text(text)
        return str(path)

    def test_every_legal_answer_is_a_choice(self):
        found = score.choices(self.line())
        self.assertEqual(len(found), 3, found)
        for name in ("Ash Blossom", "Fuwalos", "pass"):
            self.assertEqual(sum(name in c for c in found), 1, found)

    def test_only_unknown_cards_change(self):
        line, scene = score.prepared(self.line())
        deck = Counter({code(n): c for n, c in Deck(MAGNET).main.items()})
        hands = set()
        for n in range(20):
            _, _, _, zones = score.deal(line, scene, random.Random(n))
            hand = [c[0] for c in zones[1][E.HAND]]
            self.assertEqual(len(hand), 5)
            self.assertIn(code("Reinforcement of the Army"), hand)
            self.assertEqual(Counter(hand + [c[0] for c in zones[1][E.DECK]]), deck)
            self.assertEqual(zones[0][E.HAND], scene[3][0][E.HAND])
            hands.add(tuple(sorted(hand)))
        self.assertGreater(len(hands), 10)

    def test_real_hand_stays(self):
        line, scene = score.prepared(self.line())
        _, _, _, zones = score.deal(line, scene, random.Random(1), real=True)
        self.assertEqual(sorted(c[0] for c in zones[1][E.HAND]), sorted(c[0] for c in scene[3][1][E.HAND]))
        self.assertEqual(zones[1][E.DECK][-1], scene[3][1][E.DECK][-1])

    def test_same_question_same_answer(self):
        path = self.line()
        choice = next(c for c in score.choices(path) if "Ash" in c)
        self.assertEqual(score.measure((path, 3, choice, 12)), score.measure((path, 3, choice, 12)))

    def test_search_finds_the_direct_attack(self):
        """Empty field on the other side, 1 LP left: the search has to see that attacking wins."""
        path = self.line(LINE.replace("SPOT", "spot").replace("Dark Hole; Dark Hole; Dark Hole; Dark Hole", "Amazoness War Chief; Dark Hole; Dark Hole; Dark Hole"))
        line, (at, turn, _, zones) = score.prepared(path)
        scene = at, turn, [1, 8000], zones
        lua = score.script("score", scene, [], [])[0]
        search = score.Search(line, scene, lua, "pass", random.Random(1))
        self.assertLess(search.run(80), -score.LETHAL / 2)

    def test_missing_parts_are_named(self):
        for text, word in ((LINE.replace("SPOT", ""), "spot"), (LINE.replace("SPOT", "spot").replace("scene\n", ""), "scene"),
                           (LINE.replace("SPOT", "spot").replace("opp_known: Reinforcement of the Army", "opp_known: Ash Blossom & Joyous Spring"), "opp_known")):
            path = self.line(text)
            with self.assertRaisesRegex(LineError, word):
                score.deal(*score.prepared(path), random.Random(0))
